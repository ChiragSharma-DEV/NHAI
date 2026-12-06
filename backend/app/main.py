"""FastAPI application entrypoint for DPR Review Assistant."""

from __future__ import annotations

import sys
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware

_BACKEND_DIR = str(Path(__file__).resolve().parents[1])
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from app.api import audit, documents, evidence, health, observations, runs
from app.core.config import ALLOWED_CORS_ORIGINS, APP_VERSION
from app.core.errors import register_exception_handlers
from app.models.db import init_db
from app.schemas import HealthResponse


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None, None]:
    """Create storage layout and SQLite tables on application startup."""
    init_db()
    yield


app = FastAPI(
    title="DPR Review Assistant API",
    version=APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)

api_router = APIRouter(prefix="/api")
api_router.include_router(runs.router)
api_router.include_router(documents.router)
api_router.include_router(evidence.router)
api_router.include_router(observations.router)
api_router.include_router(audit.router)
api_router.include_router(health.router)

app.include_router(api_router)


@app.get("/health", response_model=HealthResponse, include_in_schema=False)
def root_health() -> HealthResponse:
    """Alias health endpoint at root /health."""
    return HealthResponse(status="ok", version=APP_VERSION)
