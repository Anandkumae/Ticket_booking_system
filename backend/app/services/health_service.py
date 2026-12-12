from app.core.config import Settings
from app.repositories.health_repository import HealthRepository
from app.schemas.health import HealthResponse


class HealthService:
    """Coordinates application and database health checks."""

    def __init__(self, repository: HealthRepository, settings: Settings) -> None:
        self.repository = repository
        self.settings = settings

    def check_health(self) -> HealthResponse:
        """Return overall service health and PostgreSQL connection status."""
        db_ok = self.repository.ping()
        return HealthResponse(
            status="ok" if db_ok else "degraded",
            service=self.settings.app_name,
            environment=self.settings.app_env,
            database="connected" if db_ok else "disconnected",
        )
