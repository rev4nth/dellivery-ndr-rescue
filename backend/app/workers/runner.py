"""Background worker: `python -m app.workers.runner`. All state is in PostgreSQL."""

import asyncio
import sys
import time
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.config import get_settings
from app.core.database import dispose_database, init_database, run_db
from app.core.logging import configure_logging, get_logger
from app.core.redis import close_state
from app.integrations.tms import TmsClient, build_tms_client_config
from app.models import Action, BackgroundJob, Conversation, NdrCase
from app.repositories.jobs import JobRepository
from app.services.conversations import answer_waiting, retry_pending_write
from app.services.ingestion import poll_open_ndrs
from app.services.outreach import run_escalation_batch, run_outreach_batch, run_reminder_batch
from app.services.voice import close_stale_calls
from app.workers.jobs import JobType

logger = get_logger("app.worker")

IDLE_SECONDS = 5.0
MAX_WRITE_RETRIES = 6


async def poll_loop(client: TmsClient, interval: int) -> None:
    while True:
        started = time.monotonic()
        try:
            await poll_open_ndrs(client)
        except Exception as exc:  # noqa: BLE001 - the next cycle resumes from the checkpoint
            logger.error("poll failed: %s", type(exc).__name__)
        await asyncio.sleep(max(5.0, interval - (time.monotonic() - started)))


async def job_loop(client: TmsClient) -> None:
    while True:
        worked = 0
        for step in (run_outreach_batch, run_reminder_batch, run_escalation_batch):
            try:
                count = await run_db(step)
                worked += count
                if count:
                    logger.info("%s handled %s", step.__name__, count)
            except Exception as exc:  # noqa: BLE001 - the transaction rolled back; jobs stay due
                logger.error("%s failed: %s", step.__name__, type(exc).__name__)
        try:
            await run_db(sweep_abandoned_writes)
            await run_db(close_stale_calls)
            worked += await retry_writes(client)
            worked += await answer_crashed_turns(client)
        except Exception as exc:  # noqa: BLE001
            logger.error("write retry failed: %s", type(exc).__name__)
        if not worked:
            await asyncio.sleep(IDLE_SECONDS)


def sweep_abandoned_writes(session: Session) -> None:
    """A process that died mid-write leaves a pending action. Queue it for reconciliation."""
    rows = session.scalars(
        select(Conversation.id)
        .join(Action, Action.case_id == Conversation.case_id)
        .join(NdrCase, NdrCase.id == Conversation.case_id)
        .where(
            Action.status == "pending",
            Action.updated_at < utcnow() - timedelta(minutes=3),
            Conversation.is_current,
            NdrCase.source == "pilot",
        )
        .distinct()
    )
    for conversation_id in rows:
        JobRepository(session).enqueue(
            JobType.WRITE_RETRY,
            {"conversation_id": conversation_id},
            utcnow(),
            dedupe_key=f"write_retry:{conversation_id}",
        )


async def retry_writes(client: TmsClient) -> int:
    jobs = await run_db(lambda s: JobRepository(s).claim(JobType.WRITE_RETRY, utcnow(), 5))
    for job in jobs:
        error = "outcome still unknown"
        try:
            settled = await retry_pending_write(job.payload["conversation_id"], client)
        except Exception as exc:  # noqa: BLE001
            settled, error = False, type(exc).__name__

        def close(session: Session, job_id=job.id, ok=settled, reason=error) -> None:
            row = session.get_one(BackgroundJob, job_id)
            row.locked_at = None
            if ok:
                row.status, row.last_error = "done", None
            elif row.attempts >= MAX_WRITE_RETRIES:
                row.status, row.last_error = "failed", reason  # already escalated to the desk
            else:
                row.status, row.last_error = "pending", reason
                row.run_after = utcnow() + timedelta(minutes=2**row.attempts)

        await run_db(close)
    return len(jobs)


async def answer_crashed_turns(client: TmsClient) -> int:
    """A finished turn clears its lease. One that ended by itself belongs to a dead process, so
    the customer never got an answer. TMS writes stay single: the idempotency key is stored."""
    expired = utcnow() - timedelta(seconds=5)
    found = await run_db(
        lambda s: list(
            s.scalars(
                select(Conversation.id)
                .join(NdrCase, NdrCase.id == Conversation.case_id)
                .where(Conversation.locked_until < expired, NdrCase.source == "pilot")
                .limit(5)
            )
        )
    )
    for conversation_id in found:
        logger.warning("answering a message left behind by a crash")
        try:
            await answer_waiting(conversation_id, client, only=None)
        except Exception as exc:  # noqa: BLE001 - the others still get their answer
            logger.error("crashed turn not answered: %s", type(exc).__name__)
    return len(found)


async def main() -> int:
    configure_logging()
    settings = get_settings()
    config = build_tms_client_config(settings, settings.tms_worker_rpm, background=True)
    if config is None or not settings.database_configured:
        logger.error("Worker needs DATABASE_URL, TMS_BASE_URL and TMS_API_KEY")
        return 1
    init_database(settings)
    client = TmsClient(config)
    logger.info("worker started")
    try:
        await asyncio.gather(poll_loop(client, settings.poll_interval_seconds), job_loop(client))
    finally:
        await client.aclose()
        await close_state()
        dispose_database()
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
