from app.core.config import Settings


def test_sqlalchemy_url_uses_psycopg_driver() -> None:
    settings = Settings(database_url="postgresql://user:pass@localhost:5432/postgres")
    assert settings.sqlalchemy_database_url().startswith("postgresql+psycopg://")
    assert settings.database_configured is True


def test_blank_database_url_is_unconfigured() -> None:
    settings = Settings(database_url="")
    assert settings.database_configured is False
