import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.agent.llm import get_llm
from app.core import database
from app.core.config import get_settings
from app.core.redis import get_state
from app.models import Base


@pytest.fixture(autouse=True)
def no_real_services(monkeypatch):
    """A developer's .env may hold real keys. Tests must never use them."""
    for name in ("REDIS_URL", "GROQ_API_KEY", "LLM_API_KEY"):
        monkeypatch.setenv(name, "")
    for cached in (get_settings, get_state, get_llm):
        cached.cache_clear()
    yield
    for cached in (get_settings, get_state, get_llm):
        cached.cache_clear()


@pytest.fixture
def db():
    """Offline database for logic tests. Live PostgreSQL is covered by scripts/live_check.py."""
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    database.set_session_factory(factory)
    yield factory
    database.set_session_factory(None)
    engine.dispose()
