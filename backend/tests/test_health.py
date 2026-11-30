from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def _client() -> TestClient:
    return TestClient(create_app(Settings(otel_enabled=False)))


def test_health():
    with _client() as client:
        r = client.get("/health")
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "ok"
        assert body["otel_enabled"] is False


def test_hello():
    with _client() as client:
        r = client.get("/api/v1/hello")
        assert r.status_code == 200
        body = r.json()
        assert body["message"] == "BorgTech Sentinel online"
        assert "version" in body
