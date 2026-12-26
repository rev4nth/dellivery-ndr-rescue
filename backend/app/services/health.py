import asyncio

from app.core.config import Settings
from app.core.database import check_database_connection
from app.core.redis import get_state
from app.schemas.health import DatabaseHealth, HealthResponse, IntegrationHealth, RedisHealth


class HealthService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def get_health(self) -> HealthResponse:
        (connected, detail), redis = await asyncio.gather(
            asyncio.to_thread(check_database_connection), get_state().status()
        )
        return HealthResponse(
            status="ok",
            app=self.settings.app_name,
            environment=self.settings.app_env,
            database=DatabaseHealth(
                configured=self.settings.database_configured,
                connected=connected,
                detail=detail,
            ),
            tms=IntegrationHealth(configured=self.settings.tms_configured),
            llm=IntegrationHealth(configured=self.settings.llm_configured),
            redis=RedisHealth(configured=redis["configured"], connected=redis["connected"]),
        )
