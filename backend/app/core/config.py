from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_DIR = Path(__file__).resolve().parents[3]
BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(ROOT_DIR / ".env", BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "development"
    app_name: str = "Dellivery NDR Rescue"
    api_v1_prefix: str = "/api/v1"
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    database_url: str = ""
    supabase_url: str = ""
    supabase_anon_key: str = ""
    supabase_service_role_key: str = ""

    llm_api_key: str = ""
    llm_model: str = ""
    llm_provider: str = "gemini"
    # Tried in order when the primary model is retired, overloaded or slow.
    llm_fallback_models: str = "gemini-3.5-flash-lite,gemini-3.1-flash-lite"
    llm_timeout_seconds: float = 6.0
    llm_budget_seconds: float = 9.0  # all models together, per customer message

    # Second provider, used only when Gemini cannot answer. Empty means Gemini, then rules.
    groq_api_key: str = ""
    groq_models: str = "openai/gpt-oss-120b,openai/gpt-oss-20b"

    # Optional. Without it every process works alone, as before.
    redis_url: str = ""
    redis_timeout_seconds: float = Field(default=0.5, gt=0, le=5)

    tms_base_url: str = ""
    tms_api_key: str = ""
    # A second TMS address whose keys the evaluation hooks also accept. The sandbox moved once.
    tms_eval_extra_url: str = ""
    eval_hooks_enabled: bool = False
    # 30 rpm per key is shared by two processes. With Redis they share it live and customers go
    # first. Without Redis each keeps to this fixed part.
    tms_worker_rpm: int = 18
    tms_api_rpm: int = 12

    # The source pack does not give reminder timings; these are configurable assumptions.
    poll_interval_seconds: int = 120
    reminder_after_minutes: int = 240
    escalate_after_minutes: int = 240
    voice_ring_minutes: int = 5

    # Required outside development: the console API returns customer data.
    ops_api_token: str = ""
    # A second token meant to be shared, for example with reviewers. It cannot change brand
    # settings. Remove it to end the access; the operator token keeps working.
    demo_api_token: str = ""
    # Used only to convert token usage into rupees.
    usd_inr: float = 90.0
    message_cost_inr: float = 0.0
    # Monthly hosting bill in rupees. 0 means "not entered", and the console says so.
    infra_monthly_inr: float = 0.0

    db_pool_size: int = Field(default=5, ge=1, le=20)
    db_max_overflow: int = Field(default=5, ge=0, le=20)
    db_pool_timeout_seconds: int = Field(default=10, ge=1, le=60)
    db_connect_timeout_seconds: int = Field(default=5, ge=1, le=30)

    @field_validator(
        "database_url",
        "supabase_url",
        "supabase_anon_key",
        "supabase_service_role_key",
        "llm_api_key",
        "llm_model",
        "groq_api_key",
        "redis_url",
        "tms_base_url",
        "tms_api_key",
        mode="before",
    )
    @classmethod
    def empty_string_as_blank(cls, value: object) -> object:
        if value is None:
            return ""
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @property
    def database_configured(self) -> bool:
        return bool(self.database_url.strip())

    @property
    def tms_configured(self) -> bool:
        return bool(self.tms_base_url.strip() and self.tms_api_key.strip())

    @property
    def llm_configured(self) -> bool:
        gemini = self.llm_api_key.strip() and self.llm_model.strip()
        return bool(gemini or self.groq_api_key.strip())

    def sqlalchemy_database_url(self) -> str:
        url = self.database_url.strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url.removeprefix("postgres://")
        if url.startswith("postgresql://"):
            return "postgresql+psycopg://" + url.removeprefix("postgresql://")
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()
