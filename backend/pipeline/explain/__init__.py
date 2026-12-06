from __future__ import annotations

from app.schemas import Evidence, Fact, Observation


def enrich(
    obs: Observation,
    facts_by_id: dict[str, Fact],
    evidence_by_id: dict[str, Evidence],
) -> Observation:
    raise NotImplementedError("pipeline.explain.enrich not implemented yet")
