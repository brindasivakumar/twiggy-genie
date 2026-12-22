import pytest
from fastapi.testclient import TestClient
from app.main import app


def test_health_endpoint():
    """Test that the health endpoint returns the expected response."""
    client = TestClient(app)
    response = client.get("/health")

    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["application"] == "Twiggy Genie API"


def test_health_app_starts():
    """Test that the FastAPI application starts successfully."""
    assert app is not None
    assert app.title == "Twiggy Genie API"