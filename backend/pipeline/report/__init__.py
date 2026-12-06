"""Annexure report exporter (`pipeline.report.build_annexure`)."""

from __future__ import annotations

from app.schemas import CoverageSummary, Evidence, Observation, Run
from pipeline.report.pdf_builder import build_pdf_annexure
from pipeline.report.xlsx_builder import build_xlsx_annexure


def build_annexure(
    run: Run,
    observations: list[Observation],
    coverage: CoverageSummary,
    evidence_by_id: dict[str, Evidence],
    fmt: str,
) -> bytes:
    """Build a DPR review annexure in 'pdf' or 'xlsx' format."""
    norm_fmt = fmt.strip().lower()
    if norm_fmt == "pdf":
        return build_pdf_annexure(run, observations, coverage, evidence_by_id)
    if norm_fmt == "xlsx":
        return build_xlsx_annexure(run, observations, coverage, evidence_by_id)
    raise ValueError(f"Unsupported annexure format: {fmt!r}. Expected 'pdf' or 'xlsx'.")


__all__ = ["build_annexure"]
