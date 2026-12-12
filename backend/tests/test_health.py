from fastapi.testclient import TestClient

from app.api.deps import get_health_service
from app.core.config import get_settings
from app.main import app
from app.repositories.health_repository import HealthRepository
from app.services.health_service import HealthService


class _FailingHealthRepository(HealthRepository):
    """Stub repository simulating an unreachable database."""

    def __init__(self) -> None:
        pass

    def ping(self) -> bool:
        return False


def test_health_endpoint_returns_ok_and_database_connected(client: TestClient) -> None:
    """GET /api/v1/health succeeds and confirms live PostgreSQL connectivity."""
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["database"] == "connected"
    assert payload["service"] == "Event Ticket Booking System"


def test_health_endpoint_returns_503_when_database_unavailable(client: TestClient) -> None:
    """GET /api/v1/health reports degraded state with 503 when database ping fails."""
    app.dependency_overrides[get_health_service] = lambda: HealthService(
        repository=_FailingHealthRepository(),
        settings=get_settings(),
    )
    try:
        response = client.get("/api/v1/health")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    payload = response.json()
    assert payload["status"] == "degraded"
    assert payload["database"] == "disconnected"
