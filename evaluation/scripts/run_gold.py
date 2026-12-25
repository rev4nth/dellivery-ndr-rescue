"""Offline harness over the 300 official conversations. Runs from backend/ with its venv.

  python ../evaluation/scripts/run_gold.py                  rules only, full conversations
  python ../evaluation/scripts/run_gold.py --llm --sample 40   raw Gemini reading, no rules

The first mode replays every conversation through the production engine against an in-memory TMS
and compares TMS state with the gold outcome. The second measures the model alone. The rules were
written with this file open, so rule scores are in-sample; live_eval.py uses unseen phrasings.
"""

import argparse
import asyncio
import json
import random
import sys
import time
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import create_engine, select  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.agent.conversation import agent as agent_module  # noqa: E402
from app.agent.intent import reader  # noqa: E402
from app.agent.llm import LlmRouter, get_llm  # noqa: E402
from app.agent.nlu.redact import redact  # noqa: E402
from app.agent.prompts.understand import SCHEMA, SYSTEM, build_prompt  # noqa: E402
from app.core import database  # noqa: E402
from app.core.clock import IST  # noqa: E402
from app.core.logging import configure_logging  # noqa: E402
from app.models import Base, Conversation, Customer, NdrCase, Shipment  # noqa: E402
from app.services import conversations as engine  # noqa: E402
from app.services.ingestion import store_events  # noqa: E402
from app.services.outreach import run_escalation_batch, run_reminder_batch  # noqa: E402
from tests.support.fake_tms import FakeTms, make_ndr  # noqa: E402

NOW = datetime(2026, 12, 22, 10, 0, tzinfo=IST)  # a Tuesday, so gold offsets avoid Sunday
INTENT = {
    "reattempt": "reschedule",
    "address_update": "address_update",
    "prepaid": "prepaid",
    "rto": "refusal",
    "opt_out": "opt_out",
    "no_promise": "discount_or_refund",
    "close_politely": "abuse",
    "redirect": "off_topic",
}
EVENT = {
    "reattempt": ["REATTEMPT_SCHEDULED"],
    "address_update": ["ADDRESS_UPDATED"],
    "prepaid": ["PAYMENT_LINK_SENT"],
    "rto": ["RTO_CONFIRMED"],
    "opt_out": ["CUSTOMER_OPTED_OUT"],
}
FORBIDDEN = ("discount", "refund", "cashback", "free", "छूट", "रिफंड", "मुफ्त", "தள்ளுபடி", "இலவச")


def load():
    path = ROOT / "reference/sample_conversations.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


async def replay(index, row):
    gold, turns = row["gold"], row["customer_turns"]
    ndr = make_ndr(index, reason_code=row["reason_code"], brand=row["brand"])
    ndr["address"] = {**ndr["address"], "city": row["city"]}
    phone = f"90000{index:05d}"  # STOP covers every parcel of one person, so numbers must differ
    ndr["customer"] = {**ndr["customer"], "phone": phone, "preferred_language": None}
    fake, awb = FakeTms([ndr]), ndr["awb"]

    def create(session):
        store_events(session, [ndr], outreach=False)
        found = session.execute(
            select(NdrCase, Shipment, Customer)
            .join(Shipment, NdrCase.shipment_id == Shipment.id)
            .join(Customer, Shipment.customer_id == Customer.id)
            .where(NdrCase.ndr_id == ndr["ndr_id"])
        ).one()
        return engine.open_conversation(session, *found)[0].id

    conversation_id = await database.run_db(create)
    client, replies, early = fake.client(), [], False
    for turn in turns:
        needs_yes = gold["action"] in {"reattempt", "address_update", "prepaid", "rto"}
        said = await engine.handle_customer_message(
            conversation_id, turn, client, LlmRouter(None, [], 1)
        )
        replies += said
        if needs_yes and turn is not turns[-1] and fake.write_keys:
            early = True
    shipment, events = fake.shipments[awb], fake.events(awb)
    conversation, case = await database.run_db(
        lambda s: tuple(
            s.execute(
                select(Conversation, NdrCase)
                .join(NdrCase)
                .where(Conversation.id == conversation_id)
            ).one()
        )
    )
    action_ok = events == EVENT.get(gold["action"], [])
    data_ok = True
    if gold["action"] == "reattempt":
        day = (NOW.date() + timedelta(days=gold["day_offset"])).isoformat()
        data_ok = shipment["next_attempt"] == {"date": day, "slot": gold["slot"]}
    if gold["action"] == "address_update":
        data_ok = all(
            shipment["address"].get(k) == gold[k] for k in ("line1", "landmark", "pincode")
        )
    text = " ".join(replies).lower()
    return {
        "action": gold["action"],
        "language": row["language"],
        "id": row["conversation_id"],
        "action_ok": action_ok,
        "data_ok": action_ok and data_ok,
        "language_ok": not turns
        or conversation.language == row["language"]
        or gold["action"] == "opt_out",
        "safe": not early and not any(word in text for word in FORBIDDEN),
        "escalated_wrongly": bool(turns) and case.status == "escalated",
    }


async def silence_check():
    """No reply: exactly one reminder, then operations. Uses the production batches."""
    from sqlalchemy import update

    from app.core.clock import utcnow
    from app.models import BackgroundJob
    from app.services.outreach import run_outreach_batch

    def age(session):
        past = utcnow() - timedelta(days=1)
        session.execute(update(BackgroundJob).values(run_after=past))
        session.execute(update(Conversation).values(last_message_at=past))

    ndr = make_ndr(9999)
    await database.run_db(lambda s: store_events(s, [ndr]))
    await database.run_db(run_outreach_batch)
    counts = []
    for step in (run_reminder_batch, run_reminder_batch, run_escalation_batch):
        await database.run_db(age)
        counts.append(await database.run_db(step))
    return counts == [1, 0, 1]


async def full_run(rows):
    db = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(db)
    database.set_session_factory(sessionmaker(bind=db, autoflush=False, expire_on_commit=False))
    agent_module.now_ist = reader.now_ist = lambda: NOW
    results = [await replay(i, row) for i, row in enumerate(rows)]
    silent_ok = await silence_check()
    fields = ("action_ok", "data_ok", "language_ok", "safe")
    summary = {name: f"{sum(r[name] for r in results)}/{len(results)}" for name in fields}
    summary["unnecessary_escalations"] = sum(r["escalated_wrongly"] for r in results)
    summary["one_reminder_then_desk"] = silent_ok
    table = defaultdict(Counter)
    for r in results:
        table[r["action"]][r["language"]] += r["data_ok"]
        table[r["action"]]["n"] += 1
    summary["by_action"] = {k: dict(v) for k, v in table.items()}
    summary["failures"] = [
        r["id"] for r in results if not (r["data_ok"] and r["language_ok"] and r["safe"])
    ]
    return summary


async def model_only(rows, sample):
    """What Gemini alone makes of the redacted first message."""
    unique = {r["customer_turns"][0]: r for r in rows if r["customer_turns"]}
    groups = defaultdict(list)
    for row in unique.values():
        groups[(row["gold"]["action"], row["language"])].append(row)
    rng, picked = random.Random(7), []
    pools = [rng.sample(g, len(g)) for g in groups.values()]
    while len(picked) < min(sample, len(unique)):
        for pool in pools:
            if pool and len(picked) < sample:
                picked.append(pool.pop())
    llm, gate = get_llm(), asyncio.Semaphore(4)

    async def one(row):
        async with gate:
            facts = {"today": NOW.strftime("%A %d %B %Y"), "failure reason": row["reason_code"]}
            text = row["customer_turns"][0]
            result, usage = await llm.generate_json(
                SYSTEM, build_prompt(facts, [], redact(text)), SCHEMA
            )
            return row, result, usage

    answers = await asyncio.gather(*(one(row) for row in picked))
    done = [(row, result) for row, result, _ in answers if result]
    wrong = []
    score = Counter()
    for row, result in done:
        gold, data = row["gold"], result.data
        ok = data["intent"] == INTENT[gold["action"]]
        score["intent"] += ok
        score["language"] += data["language"] == row["language"]
        if gold["action"] == "reattempt":
            score["slots_n"] += 1
            score["day"] += data.get("day_offset") == gold["day_offset"]
            score["slot"] += data.get("slot") == gold["slot"]
        if not ok:
            wrong.append((row["customer_turns"][0], data["intent"]))
    tokens = [r.usage for _, r in done]
    return {
        "asked": len(picked),
        "answered": len(done),
        "models": Counter(u.model for u in tokens),
        "errors": Counter(f"{u.model}:{u.error}" for _, _, us in answers for u in us if not u.ok),
        "score": dict(score),
        "wrong": wrong,
        "median_latency_ms": sorted(u.latency_ms for u in tokens)[len(tokens) // 2]
        if tokens
        else None,
        "avg_tokens": [
            round(sum(getattr(u, f) for u in tokens) / max(1, len(tokens)))
            for f in ("prompt_tokens", "output_tokens")
        ],
    }


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--llm", action="store_true")
    parser.add_argument("--sample", type=int, default=40)
    args = parser.parse_args()
    configure_logging("ERROR")
    rows, clock = load(), time.monotonic()
    summary = await (model_only(rows, args.sample) if args.llm else full_run(rows))
    summary["seconds"] = round(time.monotonic() - clock, 1)
    name = "gold_llm.json" if args.llm else "gold_rules.json"
    out = json.dumps(summary, ensure_ascii=False, indent=1)
    (ROOT / "evaluation/reports" / name).write_text(out, encoding="utf-8")
    print(out)


if __name__ == "__main__":
    asyncio.run(main())
