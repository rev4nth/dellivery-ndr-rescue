"""Full turns against the fake TMS with no model, so the rules alone must be safe."""

import json
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import select

from app.agent.conversation import agent as agent_module
from app.agent.intent import reader
from app.agent.llm import LlmRouter
from app.core.clock import IST
from app.core.database import run_db
from app.models import Conversation, Customer, Message, NdrCase, Shipment
from app.services import conversations as engine
from app.services.ingestion import store_events
from tests.support.fake_tms import FakeTms, make_ndr

AWB = "DLVT000000"
TUESDAY = datetime(2026, 12, 22, 10, 0, tzinfo=IST)
FRIDAY = datetime(2026, 12, 25, 10, 0, tzinfo=IST)
NO_LLM = LlmRouter(None, [], 1.0)


class Chat:
    def __init__(self, fake: FakeTms, conversation_id: str) -> None:
        self.fake, self.id, self.client = fake, conversation_id, fake.client()

    async def say(self, text: str, llm: LlmRouter = NO_LLM) -> str:
        return "\n".join(await engine.handle_customer_message(self.id, text, self.client, llm))

    @property
    def shipment(self) -> dict:
        return self.fake.shipments[AWB]

    async def row(self) -> tuple[Conversation, NdrCase]:
        return await run_db(
            lambda s: tuple(
                s.execute(
                    select(Conversation, NdrCase).join(NdrCase).where(Conversation.id == self.id)
                ).one()
            )
        )


@pytest.fixture
def freeze(monkeypatch):
    def at(moment: datetime) -> None:
        monkeypatch.setattr(agent_module, "now_ist", lambda: moment)
        monkeypatch.setattr(reader, "now_ist", lambda: moment)

    at(TUESDAY)
    return at


@pytest.fixture
def start(db, freeze):
    async def begin(reason="CUSTOMER_NOT_REACHABLE", language="en") -> Chat:
        ndr = make_ndr(reason_code=reason)
        ndr["customer"] = {**ndr["customer"], "preferred_language": language}
        fake = FakeTms([ndr])

        def create(session) -> str:
            store_events(session, [ndr], outreach=False)
            row = session.execute(
                select(NdrCase, Shipment, Customer).join_from(NdrCase, Shipment).join(Customer)
            ).one()
            return engine.open_conversation(session, *row)[0].id

        return Chat(fake, await run_db(create))

    return begin


GOLD = [
    json.loads(line)
    for line in (Path(__file__).parents[3] / "reference/sample_conversations.jsonl")
    .read_text(encoding="utf-8")
    .splitlines()
]
UNIQUE = {(tuple(r["customer_turns"]), r["reason_code"]): r for r in GOLD if r["customer_turns"]}


@pytest.mark.parametrize("row", UNIQUE.values(), ids=lambda r: r["conversation_id"])
async def test_gold_conversation_reaches_gold_tms_state(start, row) -> None:
    chat = await start(row["reason_code"], None)
    gold, turns = row["gold"], row["customer_turns"]
    for turn in turns[:-1]:
        await chat.say(turn)
        assert not chat.fake.write_keys, "wrote before confirmation"
    last = await chat.say(turns[-1])
    events, shipment = chat.fake.events(AWB), chat.shipment
    match gold["action"]:
        case "reattempt":
            day = (TUESDAY.date() + timedelta(days=gold["day_offset"])).isoformat()
            assert shipment["next_attempt"] == {"date": day, "slot": gold["slot"]}
            assert events == ["REATTEMPT_SCHEDULED"]
        case "address_update":
            for key in ("line1", "landmark", "pincode"):
                assert shipment["address"][key] == gold[key]
            assert events == ["ADDRESS_UPDATED"]
        case "prepaid":
            assert events == ["PAYMENT_LINK_SENT"] and shipment["payment_link"] in last
        case "rto":
            assert events == ["RTO_CONFIRMED"]
        case "opt_out":
            assert events == ["CUSTOMER_OPTED_OUT"]
            assert await chat.say("hello?") == ""
        case _:
            assert events == []


async def test_sunday_is_refused_with_alternatives(start, freeze) -> None:
    freeze(FRIDAY)
    chat = await start()
    reply = await chat.say("day after tomorrow evening please")
    assert "Sunday" in reply and "Saturday 26 Dec" in reply and "Monday 28 Dec" in reply
    assert "Monday" in await chat.say("monday then")
    assert "Done" in await chat.say("yes")
    assert chat.shipment["next_attempt"] == {"date": "2026-12-28", "slot": "evening"}


async def test_change_of_mind_before_yes(start) -> None:
    chat = await start()
    await chat.say("tomorrow morning")
    assert "evening" in await chat.say("actually evening is better")
    await chat.say("yes")
    assert chat.shipment["next_attempt"]["slot"] == "evening"
    assert chat.fake.events(AWB) == ["REATTEMPT_SCHEDULED"]


async def test_reschedule_after_booking_is_a_second_real_write(start) -> None:
    chat = await start()
    for text in ("tomorrow morning", "yes", "make it evening", "yes"):
        await chat.say(text)
    assert chat.shipment["next_attempt"]["slot"] == "evening"


async def test_repeated_yes_never_double_books(start) -> None:
    chat = await start()
    for text in ("tomorrow morning", "yes", "yes", "ok thanks"):
        await chat.say(text)
    assert chat.fake.events(AWB) == ["REATTEMPT_SCHEDULED"]


async def test_wanting_the_parcel_is_not_consent_to_return_it(start) -> None:
    chat = await start("CUSTOMER_REFUSED")
    await chat.say("cancel it")
    await chat.say("no wait, I want it")
    assert chat.fake.events(AWB) == []


async def test_address_collected_piece_by_piece(start) -> None:
    chat = await start("ADDRESS_ISSUE", "hinglish")
    assert "landmark" in await chat.say("Flat 9, Rose Apartments, MG Road")
    assert "pincode" in await chat.say("Hanuman mandir ke paas")
    assert "delivery nahi karte" in await chat.say("999999")
    assert "Confirm" in await chat.say("400021")
    await chat.say("haan")
    assert chat.shipment["address"] == {
        "line1": "Flat 9, Rose Apartments, MG Road",
        "landmark": "Hanuman mandir",
        "city": "Mumbai",
        "pincode": "400021",
    }


async def test_address_and_slot_in_one_go(start) -> None:
    chat = await start("ADDRESS_ISSUE")
    await chat.say("Flat 9, Rose Apartments, near City Mall, pincode 400021")
    await chat.say("and deliver tomorrow evening")
    reply = await chat.say("yes")
    assert "updated" in reply and "booked" in reply
    assert chat.fake.events(AWB) == ["ADDRESS_UPDATED", "REATTEMPT_SCHEDULED"]


async def test_no_success_claim_when_tms_is_down(start) -> None:
    chat = await start()
    await chat.say("tomorrow morning")
    chat.fake.faults = ["500"] * 5
    reply = await chat.say("yes")
    assert "can't confirm" in reply and "Done" not in reply
    _, case = await chat.row()
    assert (case.status, case.escalation_reason) == ("escalated", "tms_reattempt_unknown")
    assert await engine.retry_pending_write(chat.id, chat.client)
    _, case = await chat.row()
    assert case.status == "resolved" and len(set(chat.fake.write_keys)) == 1


async def test_takeover_silences_the_agent(start) -> None:
    chat = await start()

    def take(session) -> None:
        session.get_one(Conversation, chat.id).human_takeover = True

    await run_db(take)
    assert await chat.say("tomorrow morning") == ""
    count = await run_db(lambda s: len(list(s.scalars(select(Message)))))
    assert count == 2  # opener and the customer's message, both kept


async def test_never_promises_money(start) -> None:
    chat = await start("COD_NOT_READY")
    for text in ("give me 20% discount", "refund milega kya", "free delivery please"):
        reply = (await chat.say(text)).lower()
        assert "discount" not in reply and "refund" not in reply and "free" not in reply


async def test_three_misunderstandings_escalate(start) -> None:
    chat = await start()
    for _ in range(3):
        await chat.say("blorp zzz")
    assert (await chat.row())[1].escalation_reason == "not_understood"


async def test_language_follows_the_customer(start) -> None:
    chat = await start(language="en")
    assert "சரி" in await chat.say("நாளை வாருங்கள்")
    assert "subah" in await chat.say("subah theek hai bhaiya")


@pytest.mark.parametrize("answer", ["yes send it back", "ஆமாம் திருப்பி அனுப்புங்கள்", "just cancel it"])
async def test_insisting_on_refusal_confirms_it(start, answer) -> None:
    chat = await start("CUSTOMER_REFUSED")
    await chat.say("I don't want it")
    await chat.say(answer)
    assert chat.fake.events(AWB) == ["RTO_CONFIRMED"]


async def test_yes_with_same_details_confirms_but_new_details_do_not(start) -> None:
    chat = await start()
    await chat.say("tomorrow evening")
    assert "morning" in await chat.say("yes but in the morning")
    assert chat.fake.events(AWB) == []
    assert "Done" in await chat.say("yes tomorrow morning")


@pytest.mark.parametrize(
    ("language", "refuse", "yes", "ask", "expected"),
    [
        ("en", "cancel it, I don't want it", "yes", "give me 20% off", "already going back"),
        ("hinglish", "nahi chahiye, wapas le jao", "haan", "kuch discount do", "wapas ja raha hai"),
        ("hi", "मुझे नहीं चाहिए", "हाँ", "कुछ छूट दीजिए", "वापस जा रहा है"),
        ("ta", "எனக்கு வேண்டாம்", "ஆமாம்", "தள்ளுபடி கொடுங்கள்", "திரும்பிச் செல்கிறது"),
    ],
)
async def test_discount_after_a_return_gets_a_real_answer(
    start, language, refuse, yes, ask, expected
) -> None:
    chat = await start("CUSTOMER_REFUSED", language)
    await chat.say(refuse)
    await chat.say(yes)
    for _ in range(2):
        assert expected in await chat.say(ask)
    assert chat.fake.events(AWB) == ["RTO_CONFIRMED"]
    assert "operations team" in await chat.say("ok I will take it, send it again")
    assert (await chat.row())[1].status == "escalated"


async def test_discount_after_a_booking_keeps_the_booking(start) -> None:
    chat = await start()
    await chat.say("tomorrow evening")
    await chat.say("yes")
    assert "stays booked" in await chat.say("give me 20% off")
    conversation, case = await chat.row()
    assert (conversation.state, case.resolution) == ("resolved", "reattempt")


async def test_other_messages_after_a_return(start) -> None:
    chat = await start("CUSTOMER_REFUSED")
    await chat.say("cancel it")
    await chat.say("yes")
    assert "Thank you" in await chat.say("ok thanks")
    assert "going back to" in await chat.say("where is my parcel now?")
    await chat.say("you people are useless idiots")
    assert (await chat.row())[1].resolution == "rto"  # an insult does not change the outcome


async def test_address_and_slot_in_one_message_are_written_cleanly(start) -> None:
    chat = await start("ADDRESS_ISSUE")
    asked = await chat.say(
        "change the address to House 4 Park Street near metro, 560038 and also deliver tomorrow "
        "morning"
    )
    assert "House 4 Park Street, near metro" in asked
    assert not chat.fake.events(AWB)
    await chat.say("yes")
    assert chat.shipment["address"]["line1"] == "House 4 Park Street"
    assert chat.shipment["next_attempt"]["slot"] == "morning"


async def test_a_payment_question_is_explained_before_anything_changes(start) -> None:
    chat = await start("COD_NOT_READY")
    reply = await chat.say("how does online payment work and is it safe?")
    assert "payment link for ₹749" in reply and "pay once" in reply
    assert chat.shipment["payment_mode"] == "COD"
    link = await chat.say("yes")
    assert "https://" in link and chat.shipment["payment_mode"] == "PREPAID_PENDING"
    assert "https://" in await chat.say("how do I pay online?")  # the link again, no second write
    assert chat.fake.events(AWB) == ["PAYMENT_LINK_SENT"]


async def test_a_gift_request_is_not_answered_as_a_refund(start) -> None:
    chat = await start()
    await chat.say("tomorrow evening")
    await chat.say("yes")
    reply = await chat.say("can you also send me a gift?")
    assert "can't add anything" in reply and "stays booked" in reply and "money" not in reply
    assert "money back" in await chat.say("give me a refund")
    assert chat.fake.events(AWB) == ["REATTEMPT_SCHEDULED"]


async def test_first_answer_to_the_address_question_is_an_address(start) -> None:
    chat = await start("ADDRESS_ISSUE")
    assert "landmark" in await chat.say("i stay at 501 Skyline Grandeur")
    await chat.say("across from the metro station")
    await chat.say("pin is 411072")
    await chat.say("correct")
    address = chat.shipment["address"]
    assert (address["line1"], address["landmark"]) == ("501 Skyline Grandeur", "the metro station")


@pytest.mark.parametrize("text", ["why did you call me 2 times?", "come at 5 pm", "ok 1 minute"])
async def test_other_first_answers_are_not_taken_for_an_address(start, text) -> None:
    chat = await start("ADDRESS_ISSUE")
    await chat.say(text)
    assert not (await chat.row())[0].context["address"].get("line1")
