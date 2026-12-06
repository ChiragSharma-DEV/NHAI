"""Tamper-evident audit ledger query and verification endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.audit import verify_audit_chain
from app.models.db import get_db
from app.schemas import AuditListResponse

router = APIRouter(prefix="/audit", tags=["audit"])
DbSession = Annotated[Session, Depends(get_db)]


@router.get("", response_model=AuditListResponse)
def get_audit_ledger(session: DbSession) -> AuditListResponse:
    """Return all audit entries along with chain verification status."""
    return verify_audit_chain(session)


@router.post("/verify", response_model=AuditListResponse)
def verify_audit_ledger(session: DbSession) -> AuditListResponse:
    """Verify hash chain integrity across all audit entries."""
    return verify_audit_chain(session)
