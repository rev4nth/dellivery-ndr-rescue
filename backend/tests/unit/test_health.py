from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import app


def test_health_reports_unconfigured_database(monkeypatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "")
    get_settings.cache_clear()

    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["database"]["configured"] is False
    assert payload["database"]["connected"] is False
    assert "DATABASE_URL" in payload["database"]["detail"]


def test_api_status_reports_pilot_phase() -> None:
    with TestClient(app) as client:
        response = client.get("/api/v1/status")

    assert response.status_code == 200
    assert response.json()["phase"] == "pilot"
