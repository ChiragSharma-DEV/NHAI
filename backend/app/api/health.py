"""Health check endpoint."""

from __future__ import annotations

from fastapi import APIRouter

from app.core.config import APP_VERSION
from app.schemas import HealthResponse

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def get_health() -> HealthResponse:
    """Return service health and version."""
    return HealthResponse(status="ok", version=APP_VERSION)
