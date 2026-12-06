from __future__ import annotations

from app.schemas import CoverageSummary, Evidence, Observation, Run


def build_annexure(
    run: Run,
    observations: list[Observation],
    coverage: CoverageSummary,
    evidence_by_id: dict[str, Evidence],
    fmt: str,
) -> bytes:
    raise NotImplementedError("pipeline.report.build_annexure not implemented yet")
