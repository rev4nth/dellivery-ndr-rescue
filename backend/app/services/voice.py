"""Voice calls inside the customer's web chat.

The browser turns speech into text and text into speech. Every spoken turn runs through the same
engine as a typed one, so consent, validation, STOP and write-back do not differ. Addresses are
never read out or asked for by voice, because a browser may use an online speech service.
"""

import re
from datetime import timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.agent.conversation.agent import Agent
from app.agent.conversation.state import Memory, State
from app.agent.conversation.texts import say
from app.agent.intent import IntentName, rules
from app.agent.nlu import words as w
from app.core.clock import aware, now_ist, utcnow
from app.core.config import get_settings
from app.core.errors import AppError
from app.models import Conversation, Customer, NdrCase, Shipment, VoiceCall
from app.services import conversations as engine

I = IntentName  # noqa: E741
ADDRESS_FIELDS = {"line1", "landmark", "pincode"}
NO_CALL_STATES = {State.OPTED_OUT, State.RTO_CONFIRMED}
# Nothing is left for the agent to do: the customer opted out, or a person takes it from here.
ENDING_STATES = {State.OPTED_OUT, State.ESCALATED, State.CLOSED}
VOICE = {"channel": "voice"}
MAX_CALL = timedelta(minutes=15)


def was_called(session: Session, conversation_id: str) -> bool:
    statement = select(VoiceCall.id).where(VoiceCall.conversation_id == conversation_id).limit(1)
    return session.scalar(statement) is not None


def place(session: Session, conversation: Conversation, actor: str) -> VoiceCall:
    call = VoiceCall(
        conversation_id=conversation.id,
        status="ringing",
        requested_by=actor,
        ring_until=utcnow() + timedelta(minutes=get_settings().voice_ring_minutes),
    )
    session.add(call)
    engine.add_event(session, conversation.case_id, "call_started", {"actor": actor})
    return call


def request(session: Session, conversation_id: str, actor: str) -> None:
    """A desk operator asks the agent to call."""
    row = session.execute(
        select(Conversation, NdrCase, Shipment)
        .join(NdrCase, Conversation.case_id == NdrCase.id)
        .join(Shipment, NdrCase.shipment_id == Shipment.id)
        .where(Conversation.id == conversation_id)
        .with_for_update(of=Conversation)
    ).one_or_none()
    if row is None:
        raise AppError("NOT_FOUND", "No such conversation", 404)
    conversation, case, shipment = row
    stopped = shipment.opted_out or _phone_stopped(session, shipment)
    if stopped or conversation.state in NO_CALL_STATES:
        raise AppError("NOT_CALLABLE", "This customer must not be called", 409)
    if case.source != "pilot":
        raise AppError("READ_ONLY", "Evaluation conversations cannot be called", 409)
    if conversation.human_takeover:
        raise AppError("TAKEN_OVER", "Return the conversation to the agent first", 409)
    if active(session, conversation_id):
        raise AppError("ALREADY_CALLING", "A call is already in progress", 409)
    place(session, conversation, actor)


def _phone_stopped(session: Session, shipment: Shipment) -> bool:
    phone = session.scalar(select(Customer.phone_e164).where(Customer.id == shipment.customer_id))
    return bool(engine.stopped_phones(session, [phone]))


def active(session: Session, conversation_id: str, lock: bool = False) -> VoiceCall | None:
    statement = (
        select(VoiceCall)
        .where(
            VoiceCall.conversation_id == conversation_id,
            VoiceCall.status.in_(("ringing", "answered")),
        )
        .order_by(VoiceCall.created_at.desc())
        .limit(1)
    )
    call = session.scalar(statement.with_for_update() if lock else statement)
    return None if call is None or _is_stale(call) else call


def _is_stale(call: VoiceCall) -> bool:
    if call.status == "ringing":
        return aware(call.ring_until) <= utcnow()
    return call.answered_at is None or aware(call.answered_at) + MAX_CALL <= utcnow()


def view(session: Session, conversation: Conversation) -> dict[str, Any] | None:
    call = active(session, conversation.id)
    if call is None:
        return None
    language, memory = conversation.language, Memory.load(conversation.context)
    return {
        "id": call.id,
        "status": call.status,
        # What the browser says when the customer goes quiet, before it hangs up.
        "still_there": "" if memory.closing else say("call_still_there", language),
        "goodbye": say("call_goodbye" if memory.closing else "call_no_answer", language),
    }


def _settled(memory: Memory) -> bool:
    """Something was done and no question is open."""
    return bool(memory.done) and not memory.pending and not memory.awaiting


def _nothing_else(text: str, name: IntentName, asked: bool) -> bool:
    """The answer to "anything else?" is no, in any of the ways people say it."""
    if len(text.split()) > 14:
        return False
    if asked and (w.NOTHING_WANTED.search(text) or w.JUST_OK.search(text)):
        return True
    if name is I.DENY and len(text.split()) <= 7:
        return True
    vague = name in {I.CONFIRM, I.DENY, I.UNCLEAR, I.OFF_TOPIC}
    return vague and bool(w.NOTHING_ELSE.search(text))


def _has_more(text: str, name: IntentName) -> bool:
    return bool(w.ONE_MORE.search(text)) or (name is I.CONFIRM and len(text.split()) <= 4)


def wrap_up(session: Session, conversation_id: str, text: str) -> dict[str, Any] | None:
    """Handle the end of a call: "no, that's all", "bye", "call me later".

    Returns None when the message is about the delivery, which is the engine's work.
    """
    call = active(session, conversation_id, lock=True)
    if call is None or call.status != "answered":
        return None
    conversation, case, snapshot = engine._load(session, conversation_id)
    if snapshot.human_takeover or engine.says_stop(text):
        return None
    reading, _ = rules.read(text, now_ist().date())
    if reading.date or reading.slot:
        return None  # "I'm busy, come tomorrow evening" is a request
    memory, settled = snapshot.memory, _settled(snapshot.memory)
    language = snapshot.facts.rules.reply_language(reading.language or conversation.language)
    vague = reading.name in {I.CONFIRM, I.DENY, I.UNCLEAR, I.OFF_TOPIC}
    plain = " ".join(re.sub(r"[.,!?।]", " ", text).split())
    more = bool(w.MORE_TO_SAY.search(plain))
    if memory.pending and reading.name is I.CONFIRM and w.GOODBYE.search(plain):
        return None  # "yes, bye": the engine books it, then after_turn says goodbye
    done = settled and not more and _nothing_else(plain, reading.name, memory.closing)
    if done or (vague and not more and w.END_CALL.search(plain)):
        reply = say("call_goodbye" if memory.done else "call_goodbye_open", language)
        end = True
    elif settled and memory.closing and vague and _has_more(plain, reading.name):
        reply, end = say("call_go_ahead", language), False
        memory.closing = False
        conversation.context = memory.dump()
    else:
        return None
    engine.add_message(session, conversation, "customer", text, VOICE)
    engine.add_event(session, case.id, "customer_replied", VOICE)
    engine.add_message(session, conversation, "agent", reply, VOICE)
    conversation.language = language
    if end:
        _end(session, call, case.id, "completed", "the agent said goodbye")
    session.flush()
    return {"speak": reply, "end_call": end}


def after_turn(
    session: Session, conversation_id: str, replies: list[str], heard: str = ""
) -> dict[str, Any]:
    """What to say after a turn, and whether the call is over, as on a real phone."""
    speak = spoken(session, conversation_id, replies)
    call = active(session, conversation_id, lock=True)
    if call is None or call.status != "answered":
        return {"speak": speak, "end_call": False}
    conversation = session.get_one(Conversation, conversation_id)
    language, memory = conversation.language, Memory.load(conversation.context)
    if conversation.human_takeover and conversation.state != State.OPTED_OUT:
        _end(session, call, conversation.case_id, "completed", "a person took over")
        return {"speak": say("call_person", language), "end_call": True}
    if conversation.state in ENDING_STATES:
        _end(session, call, conversation.case_id, "completed", "the agent said goodbye")
        return {"speak": speak, "end_call": True}
    memory.closing = _settled(memory)
    conversation.context = memory.dump()
    if memory.done and not memory.pending and w.GOODBYE.search(heard):
        goodbye = say("call_goodbye", language)
        engine.add_message(session, conversation, "agent", goodbye, VOICE)
        _end(session, call, conversation.case_id, "completed", "the agent said goodbye")
        session.flush()
        return {"speak": f"{speak} {goodbye}".strip(), "end_call": True}
    if memory.closing:
        question = say("call_anything_else", language)
        engine.add_message(session, conversation, "agent", question, VOICE)
        speak = f"{speak} {question}".strip()
    session.flush()
    return {"speak": speak, "end_call": False}


def answer(session: Session, conversation_id: str, language: str | None = None) -> str:
    """Pick up. Returns the first thing the agent says, in the language chosen for the call."""
    call = active(session, conversation_id, lock=True)
    if call is None or call.status != "ringing":
        raise AppError("NO_CALL", "This call has ended", 409)
    conversation, case, snapshot = engine._load(session, conversation_id)
    if snapshot.human_takeover or conversation.state in NO_CALL_STATES:
        raise AppError("NO_CALL", "This call has ended", 409)
    call.status, call.answered_at = "answered", utcnow()
    if language:
        conversation.language = snapshot.facts.rules.reply_language(language)
    language = conversation.language
    engine.add_event(session, case.id, "call_answered")

    async def unused(*_: object) -> None:
        raise RuntimeError("answering a call must not write")

    agent = Agent(snapshot.facts, snapshot.memory, language, unused, unused)
    greeting = say("call_greeting", language, brand=snapshot.facts.brand)
    text = f"{greeting} {agent.current_question()}"
    engine.add_message(session, conversation, "agent", text, {"channel": "voice"})
    session.flush()
    return spoken(session, conversation_id, [text], greeting)


def hang_up(session: Session, conversation_id: str) -> None:
    call = active(session, conversation_id, lock=True)
    if call is None:
        return
    case_id = session.get_one(Conversation, conversation_id).case_id
    _end(session, call, case_id, "declined" if call.status == "ringing" else "completed")


def _end(session: Session, call: VoiceCall, case_id: str, status: str, note: str = "") -> None:
    call.status, call.ended_at = status, utcnow()
    engine.add_event(session, case_id, f"call_{status}", {"note": note} if note else None)


def close_stale_calls(session: Session) -> None:
    """Calls nobody picked up, and calls whose page was closed."""
    rows = session.execute(
        select(VoiceCall, Conversation.case_id)
        .join(Conversation, VoiceCall.conversation_id == Conversation.id)
        .where(VoiceCall.status.in_(("ringing", "answered")))
        .with_for_update(of=VoiceCall, skip_locked=True)
    ).all()
    for call, case_id in rows:
        if _is_stale(call):
            _end(session, call, case_id, "missed" if call.status == "ringing" else "completed")


def must_type(session: Session, conversation_id: str) -> bool:
    """True while the agent waits for an address, which must not be spoken."""
    row = session.execute(
        select(Conversation.context, NdrCase.reason_code)
        .join(NdrCase, Conversation.case_id == NdrCase.id)
        .where(Conversation.id == conversation_id)
    ).one()
    memory = Memory.load(row.context)
    if memory.awaiting in ADDRESS_FIELDS:
        return True
    fresh = not (memory.done or memory.pending or memory.awaiting or memory.topic)
    return fresh and row.reason_code == "ADDRESS_ISSUE"


def spoken(session: Session, conversation_id: str, replies: list[str], intro: str = "") -> str:
    """What the browser reads aloud: the reply without links and without any address."""
    if not replies:
        return ""
    conversation = session.get_one(Conversation, conversation_id)
    language = conversation.language
    if must_type(session, conversation_id):
        return f"{intro} {say('call_type_address', language)}".strip()
    pending = Memory.load(conversation.context).pending
    if any(step["type"] == "address_update" for step in pending):
        return f"{intro} {say('call_check_screen', language)}".strip()
    text = re.sub(r"https?://\S+", "", " ".join(replies))
    return " ".join(text.split())
