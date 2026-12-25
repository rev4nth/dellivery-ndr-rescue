import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core import database
from app.models import Base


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
