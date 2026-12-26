"""One turn at a time per conversation, across the API and the worker.

The lease is a short time limit in the conversation row, renewed while the turn is running. A
crashed process stops renewing, so the chat is free again within seconds. The exact time stored
also proves ownership: only the holder of that value may renew, save or release. A process that
was frozen, or cut off from the database for too long, can therefore neither write to the TMS nor
overwrite the turn that followed.
"""

import asyncio
import random
import time
from collections.abc import Callable
from datetime import datetime, timedelta

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from app.core.clock import utcnow
from app.core.database import read_db, run_db
from app.core.errors import AppError
from app.core.logging import get_logger
from app.models import Conversation

logger = get_logger(__name__)

LEASE = timedelta(seconds=20)
RENEW_SECONDS = 5.0
MAX_HOLD_SECONDS = 300.0  # a turn that hangs does not keep its customer waiting for ever


class Busy(AppError):
    def __init__(self) -> None:
        super().__init__("BUSY", "The previous message is still being processed", 409)


def _next_end() -> datetime:
    # Random microseconds make two leases different even if they start at the same moment.
    return utcnow() + LEASE + timedelta(microseconds=random.randint(1, 9999))


def _swap(session: Session, conversation_id: str, mine: datetime, new: datetime | None) -> bool:
    """Change the lease only if it is still ours."""
    changed = session.execute(
        update(Conversation)
        .where(Conversation.id == conversation_id, Conversation.locked_until == mine)
        .values(locked_until=new)
        .execution_options(synchronize_session=False)
    )
    return bool(changed.rowcount)


class Lease:
    def __init__(self, conversation_id: str, end: datetime, asked_at: float) -> None:
        self.conversation_id = conversation_id
        self._end = end
        self._good_until = asked_at + LEASE.total_seconds()  # on this computer's own clock
        self._started = asked_at
        self._lost = self._closed = self.saved = False
        self._changing = asyncio.Lock()
        self._task = asyncio.create_task(self._keep())

    async def _keep(self) -> None:
        while not self._lost and time.monotonic() - self._started < MAX_HOLD_SECONDS:
            await asyncio.sleep(RENEW_SECONDS)
            async with self._changing:
                if self._closed:
                    return
                asked_at, end = time.monotonic(), _next_end()
                try:
                    kept = await read_db(
                        lambda s, new=end: _swap(s, self.conversation_id, self._end, new)
                    )
                except Exception as exc:  # noqa: BLE001 - try again before the lease ends
                    logger.warning("lease not renewed: %s", type(exc).__name__)
                    continue
                if kept:
                    self._end, self._good_until = end, asked_at + LEASE.total_seconds()
                else:
                    self._lost = True

    def check(self) -> None:
        """Call before anything that cannot be undone."""
        if self._lost or time.monotonic() >= self._good_until:
            logger.warning("a turn lost its lease and stops")
            raise Busy

    async def save[T](self, work: Callable[[Session], T]) -> T:
        """Save the turn and give the lease back in one transaction, or change nothing."""

        def both(session: Session) -> T:
            self.finish(session)
            return work(session)

        await self._settle()
        result = await run_db(both)
        self.saved = True
        return result

    async def _settle(self) -> None:
        """Stop renewing. A renewal on its way is waited for, so `finish` knows the last value."""
        self._closed = True
        async with self._changing:
            self._task.cancel()

    def finish(self, session: Session) -> None:
        """First statement of the saving transaction: it stops if another turn took over."""
        if not _swap(session, self.conversation_id, self._end, None):
            logger.warning("a turn lost its lease and is not saved")
            raise Busy

    async def close(self) -> None:
        """Give it back without saving. Does nothing if it is saved or belongs to another."""
        if self.saved:
            return
        await self._settle()
        await read_db(lambda s: _swap(s, self.conversation_id, self._end, None))


async def take[T](
    conversation_id: str, work: Callable[[Session], T], wait_seconds: float = 0.0
) -> tuple[Lease, T]:
    """Take the lease and run `work` in one transaction."""

    def attempt(session: Session) -> tuple[bool | None, T | None]:
        taken = session.execute(
            update(Conversation)
            .where(
                Conversation.id == conversation_id,
                or_(Conversation.locked_until.is_(None), Conversation.locked_until < utcnow()),
            )
            .values(locked_until=end)
            .execution_options(synchronize_session=False)
        ).rowcount
        if taken:
            return True, work(session)
        exists = session.scalar(select(Conversation.id).where(Conversation.id == conversation_id))
        return (False if exists else None), None

    waited = 0.0
    while True:
        asked_at, end = time.monotonic(), _next_end()
        got, result = await run_db(attempt)
        if got:
            return Lease(conversation_id, end, asked_at), result
        if got is None:
            raise AppError("NOT_FOUND", "No such conversation", 404)
        if waited >= wait_seconds:
            raise Busy
        await asyncio.sleep(0.4)
        waited += 0.4
