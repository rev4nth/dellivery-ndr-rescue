import asyncio
from collections.abc import Callable, Generator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def build_engine(settings: Settings) -> Engine:
    connect_args: dict[str, object] = {
        "connect_timeout": settings.db_connect_timeout_seconds,
    }
    if settings.database_configured:
        connect_args["sslmode"] = "require"

    return create_engine(
        settings.sqlalchemy_database_url(),
        pool_pre_ping=True,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_timeout=settings.db_pool_timeout_seconds,
        connect_args=connect_args,
    )


def get_engine() -> Engine | None:
    return _engine


def init_database(settings: Settings | None = None) -> None:
    global _engine, _session_factory

    settings = settings or get_settings()
    if not settings.database_configured:
        _engine = None
        _session_factory = None
        logger.info("DATABASE_URL is not set; database engine was not created")
        return

    _engine = build_engine(settings)
    _session_factory = sessionmaker(bind=_engine, autoflush=False, expire_on_commit=False)
    logger.info("Database engine configured for Supabase PostgreSQL")


def dispose_database() -> None:
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None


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
    global _session_factory
    _session_factory = factory


async def run_db[T](work: Callable[[Session], T]) -> T:
    """Run one short transaction off the event loop. `work` must not do network calls."""

    def call() -> T:
        if _session_factory is None:
            raise RuntimeError("Database is not configured")
        with _session_factory() as session, session.begin():
            return work(session)

    return await asyncio.to_thread(call)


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
