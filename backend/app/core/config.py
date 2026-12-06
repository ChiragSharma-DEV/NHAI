"""Application configuration and storage path resolution."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

APP_VERSION = "0.1.0"
BACKEND_ROOT = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_ROOT.parent
MAX_UPLOAD_BYTES = 524288000  # 500 MB
OUT_OF_SCOPE_EXTENSIONS = frozenset({".pptx", ".kmz"})
ALLOWED_EXTENSIONS = frozenset(
    {".pdf", ".xlsx", ".xls", ".csv", ".dxf", ".dwg", ".png", ".jpg", ".txt", ".pptx", ".kmz"}
)
ALLOWED_CORS_ORIGINS = ["http://localhost:5173"]


@dataclass(frozen=True)
class Settings:
    """Runtime configuration resolved from environment variables."""

    storage_dir: Path
    ollama_url: str
    ollama_model: str | None

    @property
    def uploads_dir(self) -> Path:
        return self.storage_dir / "uploads"

    @property
    def pages_dir(self) -> Path:
        return self.storage_dir / "pages"

    @property
    def exports_dir(self) -> Path:
        return self.storage_dir / "exports"

    @property
    def db_path(self) -> Path:
        return self.storage_dir / "app.db"


def get_settings() -> Settings:
    """Read settings dynamically from environment variables."""
    raw_storage = os.getenv("DPR_STORAGE")
    if raw_storage:
        candidate = Path(raw_storage)
        storage_dir = candidate if candidate.is_absolute() else (REPO_ROOT / candidate).resolve()
    else:
        storage_dir = (BACKEND_ROOT / "storage").resolve()

    ollama_url = os.getenv("OLLAMA_URL", "http://localhost:11434")
    ollama_model = os.getenv("OLLAMA_MODEL") or None
    return Settings(
        storage_dir=storage_dir,
        ollama_url=ollama_url,
        ollama_model=ollama_model,
    )


def ensure_storage_dirs(settings: Settings | None = None) -> Settings:
    """Create all required storage subdirectories if they do not exist."""
    cfg = settings or get_settings()
    cfg.storage_dir.mkdir(parents=True, exist_ok=True)
    cfg.uploads_dir.mkdir(parents=True, exist_ok=True)
    cfg.pages_dir.mkdir(parents=True, exist_ok=True)
    cfg.exports_dir.mkdir(parents=True, exist_ok=True)
    return cfg
