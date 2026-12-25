import asyncio
import time
from collections.abc import Callable, Generator
from typing import Any

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import DisconnectionError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None
# The same connections without BEGIN and COMMIT. The database is far away, so for a single
# statement or for plain reads this saves two round trips.
_single_factory: sessionmaker[Session] | None = None
IDLE_PING_SECONDS = 20.0


def build_engine(settings: Settings) -> Engine:
    connect_args: dict[str, object] = {
        "connect_timeout": settings.db_connect_timeout_seconds,
    }
    if settings.database_configured:
        connect_args["sslmode"] = "require"

    engine = create_engine(
        settings.sqlalchemy_database_url(),
        # Error messages must not contain bound values: they hold phone numbers and addresses.
        hide_parameters=True,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_timeout=settings.db_pool_timeout_seconds,
        connect_args=connect_args,
    )
    _ping_idle_connections(engine)
    return engine


def _ping_idle_connections(engine: Engine) -> None:
    """Like pool_pre_ping, but only after a pause. A busy connection needs no extra round trip."""

    @event.listens_for(engine, "checkin")
    def remember(_: object, record: Any) -> None:
        record.info["used_at"] = time.monotonic()

    @event.listens_for(engine, "checkout")
    def check(connection: Any, record: Any, _: object) -> None:
        now = time.monotonic()
        if now - record.info.get("used_at", now) < IDLE_PING_SECONDS:
            return
        try:
            engine.dialect.do_ping(connection)
        except Exception as exc:
            raise DisconnectionError("connection was closed while idle") from exc


def get_engine() -> Engine | None:
    return _engine


def init_database(settings: Settings | None = None) -> None:
    global _engine, _session_factory, _single_factory

    settings = settings or get_settings()
    if not settings.database_configured:
        _engine = None
        _session_factory = _single_factory = None
        logger.info("DATABASE_URL is not set; database engine was not created")
        return

    _engine = build_engine(settings)
    _session_factory = sessionmaker(bind=_engine, autoflush=False, expire_on_commit=False)
    _single_factory = sessionmaker(
        bind=_engine.execution_options(isolation_level="AUTOCOMMIT"),
        autoflush=False,
        expire_on_commit=False,
    )
    logger.info("Database engine configured for Supabase PostgreSQL")


def dispose_database() -> None:
    global _engine, _session_factory, _single_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = _single_factory = None


def get_db() -> Generator[Session]:
    if _session_factory is None:
        raise RuntimeError("Database is not configured")

    session = _session_factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def set_session_factory(factory: sessionmaker[Session] | None) -> None:
    """Used by tests and scripts that bring their own engine."""
    global _session_factory, _single_factory
    _session_factory = _single_factory = factory


async def run_db[T](work: Callable[[Session], T]) -> T:
    """Run one short transaction off the event loop. `work` must not do network calls."""

    return await asyncio.to_thread(_run, _session_factory, work)


async def read_db[T](work: Callable[[Session], T]) -> T:
    """Reads, or exactly one writing statement. There is no transaction to roll back."""
    return await asyncio.to_thread(_run, _single_factory, work)


def _run[T](factory: sessionmaker[Session] | None, work: Callable[[Session], T]) -> T:
    if factory is None:
        raise RuntimeError("Database is not configured")
    with factory() as session, session.begin():
        return work(session)


def check_database_connection() -> tuple[bool, str]:
    settings = get_settings()
    if not settings.database_configured:
        return False, "DATABASE_URL is not set"

    engine = get_engine()
    if engine is None:
        return False, "Database engine is not initialised"

    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True, "Database connection succeeded"
    except Exception as exc:  # noqa: BLE001 - health must report the failure, not crash
        logger.warning("Database connectivity check failed: %s", exc.__class__.__name__)
        return False, f"Database connection failed: {exc.__class__.__name__}"
