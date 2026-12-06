"""Tests for pipeline.report.build_annexure (PDF and XLSX)."""

from __future__ import annotations

import io
import sys
from pathlib import Path

import openpyxl
import pypdf
import pytest

BACKEND_DIR = Path(__file__).resolve().parents[2]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.schemas import (
    Action,
    Category,
    ClauseRef,
    CoverageSummary,
    CoverageUnit,
    Decision,
    DocumentCoverage,
    Evidence,
    Observation,
    ObservationContext,
    ObsStatus,
    Role,
    Run,
    RunStatus,
    Severity,
    SeverityCounts,
    Value,
)
from pipeline.report import build_annexure


def _sample_payload() -> tuple[Run, list[Observation], CoverageSummary, dict[str, Evidence]]:
    run = Run(
        id="RUN-a1b2c3d4",
        name="NH-44 Appraisal & <Special> Pack",
        status=RunStatus.ready,
        document_count=2,
        counts=SeverityCounts(critical=1, major=1, minor=0, advisory=1),
        coverage_percent=75.0,
        warnings=["Sample warning: scanned page 4 low contrast"],
        created_at="2026-12-06T10:00:00Z",
        finished_at="2026-12-06T10:01:30Z",
    )

    ev1 = Evidence(
        id="EV-DOC-11111111-00001",
        document_id="DOC-11111111",
        page=3,
        bbox=[0.1, 0.2, 0.8, 0.3],
        table_id="Schedule-B",
        row=2,
        raw_text="Carriageway width proposed = 6.5 m (< 7.0 m) & cost ₹ 1,50,000",
        source="table",
    )
    ev2 = Evidence(
        id="EV-DOC-22222222-00002",
        document_id="DOC-22222222",
        page=7,
        bbox=[0.15, 0.4, 0.65, 0.48],
        raw_text="=SUM(C2:C10) BOQ Earthwork total mismatch",
        source="xlsx",
    )
    evidence_by_id = {ev1.id: ev1, ev2.id: ev2}

    obs_crit = Observation(
        id="OBS-RUN-a1b2c3d4-0001",
        run_id=run.id,
        rule_id="P3-TECH-CARRIAGEWAY-WIDTH",
        category=Category.technical,
        severity=Severity.critical,
        title="Carriageway width below minimum standard",
        summary="Proposed carriageway width 6.5 m is below 7.0 m.",
        expected=Value(value=7.0, unit="m", evidence_ids=[ev1.id]),
        found=Value(value=6.5, unit="m", evidence_ids=[ev1.id]),
        evidence_ids=[ev1.id],
        clause_refs=[
            ClauseRef(code="IRC:SP:84", clause="Cl. 4.2.1", edition="2019", verified=False)
        ],
        suggested_action="Revise carriageway width to 7.0 m or obtain approval.",
        confidence="high",
        context=ObservationContext(structure_id="MJB-01", road_category="2-Lane NH"),
        status=ObsStatus.accepted,
        ai_generated=True,
        decision=Decision(
            action=Action.accept,
            reason="Confirmed against cross-section drawing.",
            actor_name="Chief Engineer",
            actor_role=Role.approver,
            decided_at="2026-12-06T10:05:00Z",
        ),
        created_at="2026-12-06T10:01:00Z",
    )

    obs_major = Observation(
        id="OBS-RUN-a1b2c3d4-0002",
        run_id=run.id,
        rule_id="P2-BOQ-TOTAL-MISMATCH",
        category=Category.arithmetic,
        severity=Severity.major,
        title="BOQ total mismatch",
        summary="Stated BOQ total ₹ 150000 differs from item sum ₹ 145000.",
        expected=Value(value=145000, unit="INR", evidence_ids=[ev2.id]),
        found=Value(value=150000, unit="INR", evidence_ids=[ev2.id]),
        evidence_ids=[ev2.id],
        clause_refs=[
            ClauseRef(code="MoRTH", clause="Cl. 105", edition="2013", verified=True)
        ],
        suggested_action="Reconcile BOQ summary total.",
        confidence="high",
        context=ObservationContext(),
        status=ObsStatus.open,
        ai_generated=True,
        created_at="2026-12-06T10:01:05Z",
    )

    obs_adv = Observation(
        id="OBS-RUN-a1b2c3d4-0003",
        run_id=run.id,
        rule_id="P5-CODE-EDITION-DRIFT",
        category=Category.code_reference,
        severity=Severity.advisory,
        title="Superseded edition cited",
        summary="IRC:37 (2012) cited instead of 2018 edition.",
        expected=Value(value="2018", unit=None, evidence_ids=[]),
        found=Value(value="2012", unit=None, evidence_ids=[ev1.id]),
        evidence_ids=[ev1.id],
        clause_refs=[ClauseRef(code="IRC:37", clause="Sec. 4", edition="2012", verified=True)],
        suggested_action="Update reference edition.",
        confidence="medium",
        context=ObservationContext(),
        status=ObsStatus.open,
        ai_generated=True,
        created_at="2026-12-06T10:01:10Z",
    )

    coverage = CoverageSummary(
        total=4,
        checked=3,
        percent=75.0,
        by_document=[
            DocumentCoverage(
                document_id="DOC-11111111",
                filename="dpr_report.pdf",
                total=2,
                checked=1,
                percent=50.0,
            ),
            DocumentCoverage(
                document_id="DOC-22222222",
                filename="boq_estimate.xlsx",
                total=2,
                checked=2,
                percent=100.0,
            ),
        ],
        unchecked=[
            CoverageUnit(
                id="CU-DOC-11111111-00002",
                run_id=run.id,
                document_id="DOC-11111111",
                kind="drawing_label",
                ref="GAD Sheet 4",
                checked=False,
                rules_applied=[],
                unchecked_reason="unreadable_scan",
            )
        ],
    )
    # Intentionally pass unsorted to verify sorting by severity
    return run, [obs_adv, obs_major, obs_crit], coverage, evidence_by_id


def test_build_pdf_annexure_full_content_and_reopen() -> None:
    run, observations, coverage, evidence_by_id = _sample_payload()
    pdf_bytes = build_annexure(run, observations, coverage, evidence_by_id, "pdf")
    assert pdf_bytes.startswith(b"%PDF")

    reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
    assert len(reader.pages) >= 3
    page_texts = [page.extract_text() or "" for page in reader.pages]
    for idx, txt in enumerate(page_texts):
        assert txt.strip(), f"PDF page {idx + 1} is empty"

    full_text = " ".join(" ".join(page_texts).split())
    page0_norm = " ".join(page_texts[0].split())
    # Cover & severity counts
    assert run.id in page0_norm
    assert "Severity Counts Summary" in page0_norm
    assert "Critical" in page0_norm
    assert "Major" in page0_norm
    assert "Minor" in page0_norm
    assert "Advisory" in page0_norm

    # Coverage certificate & disclaimer
    assert "Verification Coverage Certificate" in full_text
    assert "Disclaimer" in full_text
    assert "ai_generated=true" in full_text
    assert "unreadable_scan" in full_text
    assert "dpr_report.pdf" in full_text

    # Observations by severity + evidence refs + clause verification tag
    assert "Critical Observations (1)" in full_text
    assert "Major Observations (1)" in full_text
    assert "Minor Observations (0)" in full_text
    assert "Advisory Observations (1)" in full_text
    assert "EV-DOC-11111111-00001" in full_text
    assert "EV-DOC-22222222-00002" in full_text
    assert "clause to be verified" in full_text
    assert "IRC:SP:84 Cl. 4.2.1" in full_text
    assert "Chief Engineer" in full_text
    assert "■" not in full_text  # ₹ sanitized to Rs.


def test_build_xlsx_annexure_sheets_and_reopen() -> None:
    run, observations, coverage, evidence_by_id = _sample_payload()
    xlsx_bytes = build_annexure(run, observations, coverage, evidence_by_id, "xlsx")

    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes), data_only=False)
    try:
        assert wb.sheetnames == ["Summary", "Observations", "Coverage", "Evidence"]

        for name in wb.sheetnames:
            ws = wb[name]
            assert ws.max_row >= 2, f"Sheet {name} has no data rows"
            assert ws.max_column >= 2, f"Sheet {name} has too few columns"

        summary_vals = [
            str(c.value)
            for row in wb["Summary"].iter_rows()
            for c in row
            if c.value is not None
        ]
        summary_blob = "\n".join(summary_vals)
        assert run.id in summary_blob
        assert "Disclaimer" in summary_blob

        obs_ws = wb["Observations"]
        assert obs_ws.cell(2, 1).value == "OBS-RUN-a1b2c3d4-0001"  # critical first
        assert obs_ws.cell(3, 1).value == "OBS-RUN-a1b2c3d4-0002"  # major second
        assert obs_ws.cell(4, 1).value == "OBS-RUN-a1b2c3d4-0003"  # advisory last
        obs_blob = "\n".join(
            str(c.value) for row in obs_ws.iter_rows() for c in row if c.value is not None
        )
        assert "clause to be verified" in obs_blob

        cov_blob = "\n".join(
            str(c.value)
            for row in wb["Coverage"].iter_rows()
            for c in row
            if c.value is not None
        )
        assert "Verification Coverage Certificate" in cov_blob
        assert "unreadable_scan" in cov_blob
        assert "CU-DOC-11111111-00002" in cov_blob

        ev_ws = wb["Evidence"]
        # Leading '=' string is stored safely as string data_type='s'
        raw_cell = ev_ws.cell(3, 8)
        assert raw_cell.value == "=SUM(C2:C10) BOQ Earthwork total mismatch"
        assert raw_cell.data_type == "s"
    finally:
        wb.close()


def test_build_annexure_empty_run_has_no_empty_sections() -> None:
    empty_run = Run(
        id="RUN-00000000",
        name="Empty Run",
        status=RunStatus.ready,
        document_count=0,
        counts=SeverityCounts(),
        coverage_percent=0.0,
        created_at="2026-12-06T10:00:00Z",
    )
    empty_cov = CoverageSummary(total=0, checked=0, percent=0.0, by_document=[], unchecked=[])

    pdf_bytes = build_annexure(empty_run, [], empty_cov, {}, "pdf")
    reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
    assert len(reader.pages) >= 3
    for idx, page in enumerate(reader.pages):
        assert (page.extract_text() or "").strip(), f"Empty PDF page {idx + 1}"
    full_text = " ".join((" ".join(page.extract_text() or "" for page in reader.pages)).split())
    assert "No critical observations recorded" in full_text
    assert "No document coverage records available" in full_text

    xlsx_bytes = build_annexure(empty_run, [], empty_cov, {}, "xlsx")
    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes))
    try:
        assert wb.sheetnames == ["Summary", "Observations", "Coverage", "Evidence"]
        for name in wb.sheetnames:
            ws = wb[name]
            assert ws.max_row >= 2, f"Sheet {name} empty on empty run"
            non_empty = [
                c.value for r in ws.iter_rows() for c in r if c.value not in (None, "")
            ]
            assert len(non_empty) >= 4, f"Sheet {name} lacks content"
    finally:
        wb.close()


def test_build_annexure_rejects_unsupported_format() -> None:
    run = Run(
        id="RUN-00000001",
        name="Bad Format",
        status=RunStatus.ready,
        created_at="2026-12-06T10:00:00Z",
    )
    cov = CoverageSummary(total=0, checked=0, percent=0.0)
    with pytest.raises(ValueError, match="Unsupported annexure format"):
        build_annexure(run, [], cov, {}, "docx")
