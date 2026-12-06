"""Precedent storage and lookup on (rule_id, structure_type) with rule_id fallback."""

from __future__ import annotations

from collections import defaultdict
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.tables import ObservationRow, PrecedentRow
from app.schemas import Action, Decision, PrecedentItem, Role


def record_precedent(
    session: Session,
    obs: ObservationRow,
    decision: Decision,
) -> PrecedentRow:
    """Persist precedent match keys and decision outcome for an observation."""
    ctx = obs.context or {}
    structure_type = ctx.get("structure_type")
    road_category = ctx.get("road_category")

    row = PrecedentRow(
        observation_id=obs.id,
        run_id=obs.run_id,
        rule_id=obs.rule_id,
        structure_type=str(structure_type) if structure_type else None,
        road_category=str(road_category) if road_category else None,
        action=decision.action.value,
        reason=decision.reason,
        actor_role=decision.actor_role.value,
        decided_at=decision.decided_at,
    )
    session.add(row)
    return row


def _match_from_pool(
    obs_id: str,
    structure_type: str | None,
    candidates: list[PrecedentRow],
) -> tuple[list[PrecedentRow], Literal["rule_and_structure_type", "rule_only"]]:
    other = [c for c in candidates if c.observation_id != obs_id]
    if structure_type:
        exact = [c for c in other if c.structure_type == structure_type]
        if exact:
            return exact, "rule_and_structure_type"
    return other, "rule_only"


def find_precedents(session: Session, obs: ObservationRow) -> list[PrecedentItem]:
    """Match historical decisions on rule_id + structure_type first, else rule_id only."""
    rows = (
        session.execute(
            select(PrecedentRow)
            .where(PrecedentRow.rule_id == obs.rule_id)
            .order_by(PrecedentRow.decided_at.desc(), PrecedentRow.id.desc())
        )
        .scalars()
        .all()
    )
    ctx = obs.context or {}
    raw_st = ctx.get("structure_type")
    structure_type = str(raw_st) if raw_st else None

    matched, basis = _match_from_pool(obs.id, structure_type, list(rows))
    return [
        PrecedentItem(
            observation_id=row.observation_id,
            action=Action(row.action),
            reason=row.reason,
            actor_role=Role(row.actor_role),
            decided_at=row.decided_at,
            match_basis=basis,
        )
        for row in matched
    ]


def count_precedents_for_observations(
    session: Session,
    observations: list[ObservationRow],
) -> dict[str, int]:
    """Compute precedent counts for a list of observations in a single DB query."""
    if not observations:
        return {}

    rule_ids = {obs.rule_id for obs in observations}
    rows = (
        session.execute(
            select(PrecedentRow).where(PrecedentRow.rule_id.in_(rule_ids))
        )
        .scalars()
        .all()
    )

    by_rule: dict[str, list[PrecedentRow]] = defaultdict(list)
    for row in rows:
        by_rule[row.rule_id].append(row)

    counts: dict[str, int] = {}
    for obs in observations:
        ctx = obs.context or {}
        raw_st = ctx.get("structure_type")
        structure_type = str(raw_st) if raw_st else None
        matched, _ = _match_from_pool(obs.id, structure_type, by_rule.get(obs.rule_id, []))
        counts[obs.id] = len(matched)
    return counts
