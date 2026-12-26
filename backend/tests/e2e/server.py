"""An isolated copy of the platform for browser tests and screenshots.

SQLite in a temporary file, the in-memory TMS and no model, so nothing leaves this computer and
no production data is read or changed. The NDR events come from the official pack.

    python -m tests.e2e.server --port 8020
"""

import argparse
import asyncio
import json
import os
import tempfile
import threading
import time
from datetime import UTC, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TOKEN = "e2e-operator-token"  # opens only this throwaway server


def configure(port: int, origins: str) -> str:
    path = Path(tempfile.mkdtemp(prefix="ndr-e2e-")) / "e2e.db"
    os.environ.update(
        DATABASE_URL=f"sqlite:///{path.as_posix()}",
        TMS_BASE_URL="https://tms.test",
        TMS_API_KEY="secret-key",
        LLM_API_KEY="",
        GROQ_API_KEY="",
        REDIS_URL="",
        OPS_API_TOKEN=TOKEN,
        APP_ENV="development",
        EVAL_HOOKS_ENABLED="true",
        CORS_ORIGINS=origins,
    )
    return os.environ["DATABASE_URL"]


# Replies played through the real agent, one list per failure reason, so every screen has content.
SCRIPTS = {
    "CUSTOMER_NOT_REACHABLE": [
        ["monday morning please", "yes"],
        ["kal shaam ko bhej do"],
        ["can I talk to a real person please"],
        ["நாளை காலை வாருங்கள்"],
    ],
    "ADDRESS_ISSUE": [
        ["flat 12 MG Road, near City Mall, 411021", "yes", "monday morning", "yes"],
        ["my pincode is wrong"],
    ],
    "CUSTOMER_REFUSED": [["I never ordered this, cancel it", "yes"], ["give me a discount"]],
    "COD_NOT_READY": [["I want to pay online", "yes"], ["STOP"]],
    "FUTURE_DELIVERY_REQUESTED": [["monday evening", "yes"], ["kaun bol raha hai"]],
}


async def seed(fake, cases: int) -> None:
    from sqlalchemy import select, update

    from app.agent.llm import LlmRouter
    from app.core.clock import utcnow
    from app.core.database import run_db
    from app.models import Conversation, NdrCase
    from app.services.conversations import handle_customer_message
    from app.services.ingestion import poll_open_ndrs
    from app.services.outreach import run_outreach_batch

    client = fake.client()
    await poll_open_ndrs(client)
    while await run_db(run_outreach_batch):
        pass
    fresh = utcnow() - timedelta(hours=1)
    await run_db(lambda s: s.execute(update(NdrCase).values(attempted_at=fresh)))
    rows = await run_db(
        lambda s: s.execute(
            select(NdrCase.reason_code, Conversation.id)
            .join(Conversation, Conversation.case_id == NdrCase.id)
            .order_by(NdrCase.ndr_id)
        ).all()
    )
    waiting: dict[str, list[str]] = {}
    for reason, conversation_id in rows:
        waiting.setdefault(reason, []).append(conversation_id)
    silent = LlmRouter([], 1)
    for reason, scripts in SCRIPTS.items():
        for script, conversation_id in zip(scripts, waiting.get(reason, []), strict=False):
            for text in script:
                await handle_customer_message(conversation_id, text, client, silent)


def keep_utc() -> None:
    """PostgreSQL returns times with a zone. SQLite forgets it, so put it back."""
    from sqlalchemy.dialects.sqlite.base import DATETIME

    plain = DATETIME.result_processor

    def zoned(self, dialect, coltype):
        read = plain(self, dialect, coltype)
        return lambda value: value and read(value).replace(tzinfo=UTC)

    DATETIME.result_processor = zoned


def keep_polling(fake) -> None:
    """Stands in for the worker, so the console sees a live feed."""
    from app.services.ingestion import poll_open_ndrs

    while True:
        time.sleep(60)
        asyncio.run(poll_open_ndrs(fake.client()))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8020)
    parser.add_argument("--cases", type=int, default=120)
    parser.add_argument("--origins", default="http://127.0.0.1:3020,http://localhost:3020")
    args = parser.parse_args()
    url = configure(args.port, args.origins)

    import uvicorn
    from sqlalchemy import create_engine

    from app.api import chat
    from app.core import database
    from app.models import Base
    from app.services import evaluation
    from tests.support.fake_tms import FakeTms

    keep_utc()

    def engine(_=None):
        return create_engine(url, connect_args={"timeout": 30, "check_same_thread": False})

    Base.metadata.create_all(engine())
    database.build_engine = engine
    lines = (ROOT / "reference/ndr_events.jsonl").read_text(encoding="utf-8").splitlines()
    fake = FakeTms([json.loads(line) for line in lines[: args.cases]])
    chat.client_for_key = lambda *_: fake.client()
    evaluation.client_for_key = lambda *_: fake.client()

    database.init_database()
    asyncio.run(seed(fake, args.cases))
    threading.Thread(target=keep_polling, args=(fake,), daemon=True).start()
    print("ready", flush=True)
    uvicorn.run("app.main:app", host="127.0.0.1", port=args.port, log_level="warning")


if __name__ == "__main__":
    main()
