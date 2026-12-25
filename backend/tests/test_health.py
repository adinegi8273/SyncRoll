from fastapi.testclient import TestClient
from backend.app.main import app

client = TestClient(app)


def test_root():
    response = client.get("/")

    assert response.status_code == 200
    assert response.json()["message"] == "Welcome to SyncRoll API"
    assert response.json()["version"] == "2.0.0"


def test_health():
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"
    assert response.json()["service"] == "syncroll-backend"


def test_invalid_endpoint():
    response = client.get("/invalid-endpoint")

    assert response.status_code == 404