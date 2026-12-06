"""Evidence lookup endpoint."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.mappers import row_to_evidence
from app.models.db import get_db
from app.models.tables import EvidenceRow
from app.schemas import ErrorCode, Evidence

router = APIRouter(prefix="/evidence", tags=["evidence"])
DbSession = Annotated[Session, Depends(get_db)]


@router.get("/{evidence_id}", response_model=Evidence)
def get_evidence(evidence_id: str, session: DbSession) -> Evidence:
    """Fetch an evidence record by ID."""
    ev = session.get(EvidenceRow, evidence_id)
    if ev is None:
        raise AppError(404, ErrorCode.NOT_FOUND, f"Evidence {evidence_id} not found")
    return row_to_evidence(ev)
