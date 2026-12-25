import hmac
from collections.abc import Generator
from typing import Annotated

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.core.errors import AppError
from app.services.health import HealthService


def settings_dep() -> Settings:
    return get_settings()


def db_session() -> Generator[Session]:
    yield from get_db()


def health_service() -> HealthService:
    return HealthService(get_settings())


SettingsDep = Annotated[Settings, Depends(settings_dep)]
HealthServiceDep = Annotated[HealthService, Depends(health_service)]


def require_operator(settings: SettingsDep, x_ops_token: Annotated[str, Header()] = "") -> None:
    """The desk API returns customer data, so production refuses to run it without a token."""
    expected = settings.ops_api_token
    if not expected:
        if settings.is_production:
            raise AppError("OPS_TOKEN_NOT_SET", "Set OPS_API_TOKEN to use the desk API", 503)
        return
    if not hmac.compare_digest(x_ops_token.encode(), expected.encode()):
        raise AppError("UNAUTHORIZED", "Operator token is missing or wrong", 401)
