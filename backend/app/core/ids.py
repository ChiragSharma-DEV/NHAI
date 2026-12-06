"""ID generation and UTC timestamp helpers matching CONTRACT section 3."""

from __future__ import annotations

import secrets
from datetime import UTC, datetime


def now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return datetime.now(UTC).isoformat()


def new_run_id() -> str:
    """Generate a Run ID in RUN-<8 hex> format."""
    return f"RUN-{secrets.token_hex(4)}"


def new_doc_id() -> str:
    """Generate a Document ID in DOC-<8 hex> format."""
    return f"DOC-{secrets.token_hex(4)}"


def format_evidence_id(doc_id: str, counter: int) -> str:
    """Format deterministic Evidence ID EV-<doc_id>-<5-digit counter>."""
    return f"EV-{doc_id}-{counter:05d}"


def format_fact_id(doc_id: str, counter: int) -> str:
    """Format deterministic Fact ID FT-<doc_id>-<5-digit counter>."""
    return f"FT-{doc_id}-{counter:05d}"


def format_coverage_id(doc_id: str, counter: int) -> str:
    """Format deterministic CoverageUnit ID CU-<doc_id>-<5-digit counter>."""
    return f"CU-{doc_id}-{counter:05d}"


def format_observation_id(run_id: str, counter: int) -> str:
    """Format deterministic Observation ID OBS-<run_id>-<4-digit counter>."""
    return f"OBS-{run_id}-{counter:04d}"


def format_audit_id(seq: int) -> str:
    """Format Audit ID AUD-<seq>."""
    return f"AUD-{seq}"
