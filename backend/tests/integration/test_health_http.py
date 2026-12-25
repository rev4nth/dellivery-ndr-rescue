from fastapi.testclient import TestClient

from app.main import app


def test_health_sets_request_id_header() -> None:
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.headers.get("X-Request-ID")
