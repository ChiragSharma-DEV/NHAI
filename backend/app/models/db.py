"""SQLite engine and session lifecycle helpers."""

from __future__ import annotations

import threading
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, ensure_storage_dirs, get_settings
from app.models.tables import Base

_engine_lock = threading.Lock()
_cached_db_path: Path | None = None
_cached_engine: Engine | None = None
_cached_sessionmaker: sessionmaker[Session] | None = None


def _configure_sqlite(dbapi_connection: Any, _connection_record: Any) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL;")
    cursor.execute("PRAGMA busy_timeout=5000;")
    cursor.execute("PRAGMA foreign_keys=ON;")
    cursor.close()


def _get_sessionmaker(settings: Settings | None = None) -> sessionmaker[Session]:
    global _cached_db_path, _cached_engine, _cached_sessionmaker

    cfg = ensure_storage_dirs(settings)
    db_path = cfg.db_path.resolve()

    with _engine_lock:
        if _cached_sessionmaker is not None and _cached_db_path == db_path:
            return _cached_sessionmaker

        if _cached_engine is not None:
            _cached_engine.dispose()

        engine = create_engine(
            f"sqlite:///{db_path.as_posix()}",
            connect_args={"check_same_thread": False},
            future=True,
        )
        event.listen(engine, "connect", _configure_sqlite)
        Base.metadata.create_all(engine)

        _cached_db_path = db_path
        _cached_engine = engine
        _cached_sessionmaker = sessionmaker(
            bind=engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )
        return _cached_sessionmaker


def init_db(settings: Settings | None = None) -> None:
    """Ensure storage directories, SQLite engine, and tables exist."""
    cfg = settings or get_settings()
    _get_sessionmaker(cfg)


def reset_engine() -> None:
    """Dispose the cached SQLAlchemy engine (used in test cleanup)."""
    global _cached_db_path, _cached_engine, _cached_sessionmaker
    with _engine_lock:
        if _cached_engine is not None:
            _cached_engine.dispose()
        _cached_db_path = None
        _cached_engine = None
        _cached_sessionmaker = None


@contextmanager
def session_scope(settings: Settings | None = None) -> Generator[Session, None, None]:
    """Provide a transactional SQLAlchemy session scope."""
    factory = _get_sessionmaker(settings)
    session = factory()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a SQLAlchemy session."""
    factory = _get_sessionmaker()
    session = factory()
    try:
        yield session
    finally:
        session.close()
