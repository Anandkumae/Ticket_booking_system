from typing import Literal

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Response schema for the API and database health check endpoint."""

    status: Literal["ok", "degraded"]
    service: str
    environment: str
    database: Literal["connected", "disconnected"]
