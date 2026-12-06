"""OpenPyXL XLSX annexure generator for DPR review runs."""

from __future__ import annotations

import io
from collections import defaultdict
from typing import Any

import openpyxl
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from app.schemas import CoverageSummary, Evidence, Observation, ObsStatus, Run
from pipeline.report.common import (
    AI_DISCLAIMER,
    COVERAGE_DISCLAIMER,
    SEVERITY_LABELS,
    SEVERITY_ORDER,
    collect_obs_evidence_ids,
    compute_effective_counts,
    compute_status_counts,
    format_clause_refs,
    format_context,
    format_decision,
    format_value,
    sanitize_xlsx_text,
    sort_observations,
)

_HEADER_FILL = PatternFill(start_color="1E3A5F", end_color="1E3A5F", fill_type="solid")
_SUBHEADER_FILL = PatternFill(start_color="E2E8F0", end_color="E2E8F0", fill_type="solid")
_WARN_FILL = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")
_HEADER_FONT = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
_SECTION_FONT = Font(name="Calibri", size=11, bold=True, color="1E3A5F")
_BOLD_FONT = Font(name="Calibri", size=10, bold=True, color="0F172A")
_BODY_FONT = Font(name="Calibri", size=10, color="0F172A")
_THIN_SIDE = Side(border_style="thin", color="CBD5E1")
_CELL_BORDER = Border(left=_THIN_SIDE, right=_THIN_SIDE, top=_THIN_SIDE, bottom=_THIN_SIDE)
_WRAP_ALIGN = Alignment(vertical="top", wrap_text=True)


def _write_cell(
    ws: Worksheet,
    row: int,
    col: int,
    value: Any,
    *,
    font: Font = _BODY_FONT,
    fill: PatternFill | None = None,
    border: Border | None = _CELL_BORDER,
) -> None:
    cell = ws.cell(row=row, column=col)
    if isinstance(value, str):
        cell.value = sanitize_xlsx_text(value)
        cell.data_type = "s"
    else:
        cell.value = value
    cell.font = font
    cell.alignment = _WRAP_ALIGN
    if fill is not None:
        cell.fill = fill
    if border is not None:
        cell.border = border


def _write_header_row(ws: Worksheet, row: int, headers: list[str]) -> None:
    for idx, title in enumerate(headers, start=1):
        _write_cell(ws, row, idx, title, font=_HEADER_FONT, fill=_HEADER_FILL)


def _auto_fit_columns(ws: Worksheet, min_width: int = 12, max_width: int = 56) -> None:
    for col_idx in range(1, ws.max_column + 1):
        max_len = min_width
        for row_idx in range(1, ws.max_row + 1):
            val = ws.cell(row=row_idx, column=col_idx).value
            if val is None:
                continue
            longest_line = max((len(line) for line in str(val).splitlines()), default=0)
            max_len = max(max_len, min(longest_line + 3, max_width))
        ws.column_dimensions[get_column_letter(col_idx)].width = max_len


def _build_summary_sheet(
    ws: Worksheet,
    run: Run,
    observations: list[Observation],
    coverage: CoverageSummary,
) -> None:
    _write_cell(
        ws,
        1,
        1,
        "NHAI DPR Review Assistant — Appraisal Annexure Summary",
        font=Font(name="Calibri", size=13, bold=True, color="1E3A5F"),
        border=None,
    )
    _write_cell(ws, 2, 1, AI_DISCLAIMER, font=_BODY_FONT, fill=_WARN_FILL)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=3)

    row = 4
    _write_header_row(ws, row, ["Run Field", "Value"])
    cov_pct = (
        run.coverage_percent
        if run.coverage_percent is not None
        else coverage.percent
    )
    meta_pairs: list[tuple[str, Any]] = [
        ("Run ID", run.id),
        ("Run Name", run.name),
        ("Status", run.status.value),
        ("Document Count", run.document_count),
        ("Total Observations", len(observations)),
        ("Coverage Percent", round(float(cov_pct), 2)),
        ("Created At", run.created_at),
        ("Finished At", run.finished_at or "In progress"),
        ("Warnings", "; ".join(run.warnings) if run.warnings else "None"),
    ]
    for label, val in meta_pairs:
        row += 1
        _write_cell(ws, row, 1, label, font=_BOLD_FONT, fill=_SUBHEADER_FILL)
        _write_cell(ws, row, 2, val)

    row += 2
    _write_header_row(ws, row, ["Severity", "Count"])
    sev_counts = compute_effective_counts(run, observations)
    for sev in SEVERITY_ORDER:
        row += 1
        _write_cell(ws, row, 1, SEVERITY_LABELS[sev], font=_BOLD_FONT)
        _write_cell(ws, row, 2, sev_counts[sev])
    row += 1
    _write_cell(ws, row, 1, "Total", font=_BOLD_FONT, fill=_SUBHEADER_FILL)
    _write_cell(ws, row, 2, sum(sev_counts.values()), font=_BOLD_FONT, fill=_SUBHEADER_FILL)

    row += 2
    _write_header_row(ws, row, ["Observation Status", "Count"])
    status_counts = compute_status_counts(observations)
    for st in ObsStatus:
        row += 1
        _write_cell(ws, row, 1, st.value, font=_BOLD_FONT)
        _write_cell(ws, row, 2, status_counts[st])

    _auto_fit_columns(ws)


def _build_observations_sheet(ws: Worksheet, observations: list[Observation]) -> None:
    headers = [
        "Observation ID",
        "Rule ID",
        "Category",
        "Severity",
        "Status",
        "Title",
        "Summary",
        "Expected",
        "Found",
        "Suggested Action",
        "Confidence",
        "AI Generated",
        "Clause Refs",
        "Clause Verification",
        "Evidence IDs",
        "Context",
        "Decision",
        "Created At",
    ]
    _write_header_row(ws, 1, headers)
    ws.freeze_panes = "A2"

    ordered = sort_observations(observations)
    if not ordered:
        _write_cell(ws, 2, 1, "No observations recorded for this run.", font=_BOLD_FONT)
        for col_idx in range(2, len(headers) + 1):
            _write_cell(ws, 2, col_idx, "—")
        _auto_fit_columns(ws)
        return

    for row_idx, obs in enumerate(ordered, start=2):
        if not obs.clause_refs or any(not c.verified for c in obs.clause_refs):
            clause_status = "clause to be verified"
        else:
            clause_status = "verified"

        ev_ids = collect_obs_evidence_ids(obs)
        values: list[Any] = [
            obs.id,
            obs.rule_id,
            obs.category.value,
            obs.severity.value,
            obs.status.value,
            obs.title,
            obs.summary,
            format_value(obs.expected),
            format_value(obs.found),
            obs.suggested_action,
            obs.confidence,
            "true" if obs.ai_generated else "false",
            format_clause_refs(obs.clause_refs),
            clause_status,
            ", ".join(ev_ids) if ev_ids else "None",
            format_context(obs),
            format_decision(obs),
            obs.created_at,
        ]
        for col_idx, val in enumerate(values, start=1):
            _write_cell(ws, row_idx, col_idx, val)

    _auto_fit_columns(ws)


def _build_coverage_sheet(ws: Worksheet, coverage: CoverageSummary) -> None:
    _write_cell(ws, 1, 1, "Verification Coverage Certificate", font=_SECTION_FONT, border=None)
    _write_cell(ws, 2, 1, COVERAGE_DISCLAIMER, font=_BODY_FONT, fill=_WARN_FILL)
    ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=6)

    row = 4
    _write_header_row(ws, row, ["Coverage Metric", "Value"])
    unchecked_total = max(coverage.total - coverage.checked, len(coverage.unchecked))
    for label, val in [
        ("Total Extractable Units", coverage.total),
        ("Checked Units", coverage.checked),
        ("Unchecked Units", unchecked_total),
        ("Coverage Percent", round(float(coverage.percent), 2)),
    ]:
        row += 1
        _write_cell(ws, row, 1, label, font=_BOLD_FONT, fill=_SUBHEADER_FILL)
        _write_cell(ws, row, 2, val)

    row += 2
    _write_cell(ws, row, 1, "Per-Document Coverage", font=_SECTION_FONT, border=None)
    row += 1
    _write_header_row(
        ws,
        row,
        ["Document ID", "Filename", "Checked", "Total", "Unchecked", "Coverage %"],
    )
    if coverage.by_document:
        for dc in coverage.by_document:
            row += 1
            doc_unchecked = max(dc.total - dc.checked, 0)
            for col_idx, val in enumerate(
                [dc.document_id, dc.filename, dc.checked, dc.total, doc_unchecked, round(dc.percent, 2)],
                start=1,
            ):
                _write_cell(ws, row, col_idx, val)
    else:
        row += 1
        _write_cell(ws, row, 1, "—")
        _write_cell(ws, row, 2, "No document coverage records available.")
        _write_cell(ws, row, 3, 0)
        _write_cell(ws, row, 4, 0)
        _write_cell(ws, row, 5, 0)
        _write_cell(ws, row, 6, 0.0)

    row += 2
    _write_cell(ws, row, 1, "Unchecked Units", font=_SECTION_FONT, border=None)
    row += 1
    _write_header_row(
        ws,
        row,
        ["Coverage Unit ID", "Document ID", "Kind", "Reference", "Checked", "Unchecked Reason"],
    )
    if coverage.unchecked:
        for cu in coverage.unchecked:
            row += 1
            for col_idx, val in enumerate(
                [
                    cu.id,
                    cu.document_id,
                    cu.kind,
                    cu.ref,
                    "false" if not cu.checked else "true",
                    cu.unchecked_reason or "unspecified",
                ],
                start=1,
            ):
                _write_cell(ws, row, col_idx, val)
    else:
        row += 1
        _write_cell(ws, row, 1, "—")
        _write_cell(ws, row, 2, "—")
        _write_cell(ws, row, 3, "—")
        _write_cell(ws, row, 4, "All extracted units were checked (0 unchecked units).")
        _write_cell(ws, row, 5, "true")
        _write_cell(ws, row, 6, "None")

    _auto_fit_columns(ws)


def _build_evidence_sheet(
    ws: Worksheet,
    observations: list[Observation],
    evidence_by_id: dict[str, Evidence],
) -> None:
    headers = [
        "Evidence ID",
        "Document ID",
        "Page",
        "Source",
        "Table ID",
        "Row",
        "BBox",
        "Raw Text",
        "Linked Observation IDs",
        "Attrs",
    ]
    _write_header_row(ws, 1, headers)
    ws.freeze_panes = "A2"

    obs_by_ev: dict[str, list[str]] = defaultdict(list)
    for obs in sort_observations(observations):
        for eid in collect_obs_evidence_ids(obs):
            obs_by_ev[eid].append(obs.id)

    if not evidence_by_id:
        _write_cell(ws, 2, 1, "No evidence records available for this run.", font=_BOLD_FONT)
        for col_idx in range(2, len(headers) + 1):
            _write_cell(ws, 2, col_idx, "—")
        _auto_fit_columns(ws)
        return

    for row_idx, eid in enumerate(sorted(evidence_by_id.keys()), start=2):
        ev = evidence_by_id[eid]
        bbox_str = ", ".join(f"{v:.4f}" for v in ev.bbox) if ev.bbox else "—"
        attrs_str = (
            ", ".join(f"{k}={v}" for k, v in sorted(ev.attrs.items())) if ev.attrs else "—"
        )
        linked = ", ".join(obs_by_ev.get(eid, [])) or "—"
        values: list[Any] = [
            ev.id,
            ev.document_id,
            ev.page,
            ev.source,
            ev.table_id or "—",
            ev.row if ev.row is not None else "—",
            bbox_str,
            ev.raw_text,
            linked,
            attrs_str,
        ]
        for col_idx, val in enumerate(values, start=1):
            _write_cell(ws, row_idx, col_idx, val)

    _auto_fit_columns(ws)


def build_xlsx_annexure(
    run: Run,
    observations: list[Observation],
    coverage: CoverageSummary,
    evidence_by_id: dict[str, Evidence],
) -> bytes:
    """Render the DPR review annexure workbook with Summary, Observations, Coverage, and Evidence sheets."""
    wb = openpyxl.Workbook()
    ws_summary = wb.active
    assert ws_summary is not None
    ws_summary.title = "Summary"

    ws_obs = wb.create_sheet(title="Observations")
    ws_cov = wb.create_sheet(title="Coverage")
    ws_ev = wb.create_sheet(title="Evidence")

    _build_summary_sheet(ws_summary, run, observations, coverage)
    _build_observations_sheet(ws_obs, observations)
    _build_coverage_sheet(ws_cov, coverage)
    _build_evidence_sheet(ws_ev, observations, evidence_by_id)

    buf = io.BytesIO()
    wb.save(buf)
    wb.close()
    return buf.getvalue()
