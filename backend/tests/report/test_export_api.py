"""API integration tests for GET /api/runs/{run_id}/export?format=pdf|xlsx."""

from __future__ import annotations

import io
import sys
import types
from collections.abc import Generator
from pathlib import Path

import openpyxl
import pypdf
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[2]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.ids import format_coverage_id, format_evidence_id, format_fact_id, now_iso
from app.main import app
from app.models.db import init_db, reset_engine
from app.schemas import (
    Category,
    ChecksResult,
    ClauseRef,
    CoverageUnit,
    DocKind,
    Evidence,
    Fact,
    Observation,
    ObservationContext,
    PageInfo,
    Severity,
    Value,
)
from pipeline.run import process_run


@pytest.fixture()
def api_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    target = tmp_path / "storage"
    monkeypatch.setenv("DPR_STORAGE", str(target))
    reset_engine()
    init_db()
    with TestClient(app) as client:
        yield client
    reset_engine()


def test_export_endpoints_return_valid_pdf_and_xlsx_for_processed_run(
    api_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run_id = api_client.post("/api/runs", json={"name": "Export Integration Run"}).json()["id"]
    upload_resp = api_client.post(
        f"/api/runs/{run_id}/documents",
        files=[("files", ("schedule.pdf", b"%PDF-1.4 sample", "application/pdf"))],
    )
    assert upload_resp.status_code == 201
    doc_id = upload_resp.json()[0]["id"]

    # Stub upstream ingest/render/extract/checks while keeping real pipeline.explain and pipeline.report
    ingest_mod = types.ModuleType("pipeline.ingest")
    ingest_mod.classify = lambda path: DocKind.schedule  # type: ignore[attr-defined]

    render_mod = types.ModuleType("pipeline.render")

    def fake_render(path: Path, document_id: str, out_dir: Path, dpi: int = 150) -> list[PageInfo]:
        (out_dir / "1.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        return [PageInfo(no=1, width_px=800, height_px=1100)]

    render_mod.render_pages = fake_render  # type: ignore[attr-defined]

    extract_mod = types.ModuleType("pipeline.extract")

    def fake_extract(
        path: Path, document_id: str, kind: DocKind
    ) -> tuple[list[Fact], list[Evidence]]:
        ev = Evidence(
            id=format_evidence_id(document_id, 1),
            document_id=document_id,
            page=2,
            bbox=[0.1, 0.2, 0.7, 0.26],
            table_id="Schedule-1",
            row=0,
            raw_text="Box Culvert BC-01 carriageway width 6.5 m",
            source="table",
        )
        fact = Fact(
            id=format_fact_id(document_id, 1),
            document_id=document_id,
            kind="design_param",
            key="carriageway_width",
            value=6.5,
            unit="m",
            attrs={"structure_id": "BC-01"},
            evidence_ids=[ev.id],
        )
        return [fact], [ev]

    extract_mod.extract_document = fake_extract  # type: ignore[attr-defined]

    checks_mod = types.ModuleType("pipeline.checks")

    def fake_run_all(
        facts: list[Fact],
        evidence_by_id: dict[str, Evidence],
        rules_dir: Path,
        target_run_id: str,
    ) -> ChecksResult:
        ev_id = next(iter(evidence_by_id.keys()))
        obs = Observation(
            id=f"OBS-{target_run_id}-0001",
            run_id=target_run_id,
            rule_id="P3-TECH-CARRIAGEWAY-WIDTH",
            category=Category.technical,
            severity=Severity.major,
            title="Carriageway width below standard",
            summary="Carriageway width is 6.5 m instead of 7.0 m.",
            expected=Value(value=7.0, unit="m", evidence_ids=[]),
            found=Value(value=6.5, unit="m", evidence_ids=[ev_id]),
            evidence_ids=[ev_id],
            clause_refs=[
                ClauseRef(code="IRC:73", clause="Cl. 6.2", edition="2023", verified=False)
            ],
            suggested_action="Widen carriageway to 7.0 m.",
            confidence="high",
            context=ObservationContext(structure_id="BC-01"),
            created_at=now_iso(),
        )
        cu_checked = CoverageUnit(
            id=format_coverage_id(doc_id, 1),
            run_id=target_run_id,
            document_id=doc_id,
            kind="schedule_row",
            ref="BC-01",
            checked=True,
            rules_applied=["P3-TECH-CARRIAGEWAY-WIDTH"],
        )
        cu_unchecked = CoverageUnit(
            id=format_coverage_id(doc_id, 2),
            run_id=target_run_id,
            document_id=doc_id,
            kind="drawing_label",
            ref="Sheet-3",
            checked=False,
            rules_applied=[],
            unchecked_reason="unreadable_scan",
        )
        return ChecksResult(observations=[obs], coverage_units=[cu_checked, cu_unchecked])

    checks_mod.run_all = fake_run_all  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "pipeline.ingest", ingest_mod)
    monkeypatch.setitem(sys.modules, "pipeline.render", render_mod)
    monkeypatch.setitem(sys.modules, "pipeline.extract", extract_mod)
    monkeypatch.setitem(sys.modules, "pipeline.checks", checks_mod)

    process_run(run_id)
    run_data = api_client.get(f"/api/runs/{run_id}").json()
    assert run_data["status"] == "ready"
    assert not any("explain" in w for w in run_data["warnings"])

    # Export PDF
    pdf_resp = api_client.get(f"/api/runs/{run_id}/export?format=pdf")
    assert pdf_resp.status_code == 200, pdf_resp.text
    assert pdf_resp.headers["content-type"] == "application/pdf"
    short_id = run_id.removeprefix("RUN-")
    assert f'filename="DPR_review_{short_id}.pdf"' in pdf_resp.headers["content-disposition"]
    assert pdf_resp.content.startswith(b"%PDF")

    reader = pypdf.PdfReader(io.BytesIO(pdf_resp.content))
    assert len(reader.pages) >= 3
    pdf_text = " ".join((page.extract_text() or "") for page in reader.pages)
    pdf_norm = " ".join(pdf_text.split())
    assert run_id in pdf_norm
    assert "clause to be verified" in pdf_norm
    assert "unreadable_scan" in pdf_norm
    assert "Box Culvert BC-01 carriageway width 6.5 m" in pdf_norm

    # Export XLSX
    xlsx_resp = api_client.get(f"/api/runs/{run_id}/export?format=xlsx")
    assert xlsx_resp.status_code == 200, xlsx_resp.text
    assert (
        xlsx_resp.headers["content-type"]
        == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    assert f'filename="DPR_review_{short_id}.xlsx"' in xlsx_resp.headers["content-disposition"]

    wb = openpyxl.load_workbook(io.BytesIO(xlsx_resp.content))
    try:
        assert wb.sheetnames == ["Summary", "Observations", "Coverage", "Evidence"]
        obs_vals = "\n".join(
            str(c.value) for r in wb["Observations"].iter_rows() for c in r if c.value is not None
        )
        assert "P3-TECH-CARRIAGEWAY-WIDTH" in obs_vals
        assert "clause to be verified" in obs_vals
        ev_vals = "\n".join(
            str(c.value) for r in wb["Evidence"].iter_rows() for c in r if c.value is not None
        )
        assert "Box Culvert BC-01 carriageway width 6.5 m" in ev_vals
    finally:
        wb.close()


def test_export_errors_on_unknown_run_or_bad_format(api_client: TestClient) -> None:
    missing = api_client.get("/api/runs/RUN-ffffffff/export?format=pdf")
    assert missing.status_code == 404

    run_id = api_client.post("/api/runs", json={"name": "Bad Format Check"}).json()["id"]
    bad_fmt = api_client.get(f"/api/runs/{run_id}/export?format=csv")
    assert bad_fmt.status_code in (400, 422)
