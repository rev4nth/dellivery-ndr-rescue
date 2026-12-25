from pydantic import BaseModel


class DatabaseHealth(BaseModel):
    configured: bool
    connected: bool
    detail: str


class IntegrationHealth(BaseModel):
    configured: bool


class HealthResponse(BaseModel):
    status: str
    app: str
    environment: str
    database: DatabaseHealth
    tms: IntegrationHealth
    llm: IntegrationHealth
