from app.core.config import Settings
from app.core.database import check_database_connection
from app.schemas.health import DatabaseHealth, HealthResponse, IntegrationHealth


class HealthService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def get_health(self) -> HealthResponse:
        connected, detail = check_database_connection()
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
        )
