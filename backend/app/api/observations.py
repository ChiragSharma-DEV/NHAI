"""Observation detail, decision workflow, and precedent endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.audit import append_audit_entry_locked, audit_write_lock
from app.core.errors import AppError
from app.core.ids import now_iso
from app.core.mappers import row_to_observation
from app.models.db import get_db
from app.models.tables import ObservationRow
from app.schemas import (
    Action,
    Decision,
    DecisionRequest,
    ErrorCode,
    Observation,
    ObsStatus,
    PrecedentItem,
    Role,
)
from pipeline.precedent import (
    count_precedents_for_observations,
    find_precedents,
    record_precedent,
)

router = APIRouter(prefix="/observations", tags=["observations"])
DbSession = Annotated[Session, Depends(get_db)]

_ACTION_TO_STATUS = {
    Action.accept: ObsStatus.accepted,
    Action.reject: ObsStatus.rejected,
    Action.override: ObsStatus.overridden,
}


def _get_obs_or_404(session: Session, obs_id: str) -> ObservationRow:
    obs = session.get(ObservationRow, obs_id)
    if obs is None:
        raise AppError(404, ErrorCode.NOT_FOUND, f"Observation {obs_id} not found")
    return obs


@router.get("/{obs_id}", response_model=Observation)
def get_observation(obs_id: str, session: DbSession) -> Observation:
    """Return a single observation with its current precedent count."""
    obs = _get_obs_or_404(session, obs_id)
    counts = count_precedents_for_observations(session, [obs])
    return row_to_observation(obs, precedent_count=counts.get(obs.id, 0))


@router.post("/{obs_id}/decision", response_model=Observation)
def decide_observation(
    obs_id: str,
    body: DecisionRequest,
    session: DbSession,
) -> Observation:
    """Record an officer accept/reject/override decision with role & audit guarantees."""
    with audit_write_lock:
        obs = _get_obs_or_404(session, obs_id)

        if obs.decision is not None:
            raise AppError(
                409,
                ErrorCode.CONFLICT,
                f"Observation {obs_id} already has a recorded decision",
            )

        if obs.severity == "critical" and body.actor_role != Role.approver:
            raise AppError(
                403,
                ErrorCode.FORBIDDEN,
                "Changes to critical observations require actor_role='approver'",
            )

        actor_name = body.actor_name.strip()
        if not actor_name:
            raise AppError(400, ErrorCode.VALIDATION, "actor_name must not be empty")

        reason = body.reason.strip() if body.reason is not None else None
        if body.action in (Action.reject, Action.override) and (not reason or len(reason) < 10):
            raise AppError(
                400,
                ErrorCode.VALIDATION,
                f"{body.action.value} requires a reason of at least 10 characters",
            )

        if body.action == Action.override and body.new_severity is None:
            raise AppError(
                400,
                ErrorCode.VALIDATION,
                "override requires new_severity",
            )

        new_status = _ACTION_TO_STATUS[body.action]
        decision = Decision(
            action=body.action,
            reason=reason,
            new_severity=body.new_severity if body.action == Action.override else None,
            actor_name=actor_name,
            actor_role=body.actor_role,
            decided_at=now_iso(),
        )

        previous_status = obs.status
        obs.status = new_status.value
        obs.decision = decision.model_dump(mode="json")

        record_precedent(session, obs, decision)

        append_audit_entry_locked(
            session,
            actor_name=actor_name,
            actor_role=body.actor_role,
            action=body.action.value,
            entity_type="observation",
            entity_id=obs.id,
            payload={
                "run_id": obs.run_id,
                "rule_id": obs.rule_id,
                "previous_status": previous_status,
                "new_status": new_status.value,
                "reason": decision.reason,
                "new_severity": decision.new_severity.value if decision.new_severity else None,
            },
        )
        session.commit()
        session.refresh(obs)

    counts = count_precedents_for_observations(session, [obs])
    return row_to_observation(obs, precedent_count=counts.get(obs.id, 0))


@router.get("/{obs_id}/precedents", response_model=list[PrecedentItem])
def get_observation_precedents(
    obs_id: str,
    session: DbSession,
) -> list[PrecedentItem]:
    """Return historical decisions matching this observation."""
    obs = _get_obs_or_404(session, obs_id)
    return find_precedents(session, obs)
