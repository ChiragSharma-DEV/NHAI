"""Tests for pipeline orchestration, graceful NotImplementedError, and run queries."""

from __future__ import annotations

import sys
import time
import types
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.ids import (
    format_coverage_id,
    format_evidence_id,
    format_fact_id,
    format_observation_id,
    now_iso,
)
from app.schemas import (
    Category,
    ChecksResult,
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


def test_process_run_handles_missing_stages_without_sticking(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run_id = client.post("/api/runs", json={"name": "No Pipeline Yet"}).json()["id"]
    client.post(
        f"/api/runs/{run_id}/documents",
        files=[("files", ("notes.txt", b"Chainage KM 10+000", "text/plain"))],
    )

    for stage_mod in (
        "pipeline.ingest",
        "pipeline.render",
        "pipeline.extract",
        "pipeline.checks",
        "pipeline.explain",
    ):
        monkeypatch.setitem(sys.modules, stage_mod, types.ModuleType(stage_mod))

    proc_resp = client.post(f"/api/runs/{run_id}/process")
    assert proc_resp.status_code == 202
    assert proc_resp.json()["status"] == "processing"

    deadline = time.monotonic() + 3.0
    run = proc_resp.json()
    while run["status"] == "processing" and time.monotonic() < deadline:
        time.sleep(0.05)
        run = client.get(f"/api/runs/{run_id}").json()

    assert run["status"] == "failed"
    assert run["progress"]["stage"] == "persist"
    assert run["progress"]["percent"] == 100
    assert len(run["warnings"]) >= 1


def test_process_run_partial_doc_failure_and_full_outputs(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    run_id = client.post("/api/runs", json={"name": "Full Pipeline Stub Run"}).json()["id"]
    upload = client.post(
        f"/api/runs/{run_id}/documents",
        files=[
            ("files", ("good.pdf", b"%PDF-1.4 good", "application/pdf")),
            ("files", ("bad.pdf", b"%PDF-1.4 bad", "application/pdf")),
        ],
    ).json()
    good_id = upload[0]["id"]
    bad_id = upload[1]["id"]

    ingest_mod = types.ModuleType("pipeline.ingest")
    ingest_mod.classify = lambda path: DocKind.dpr_report if "good" in path.name else DocKind.schedule  # type: ignore[attr-defined]

    render_mod = types.ModuleType("pipeline.render")

    def fake_render(path: Path, document_id: str, out_dir: Path, dpi: int = 150) -> list[PageInfo]:
        (out_dir / "1.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        return [PageInfo(no=1, width_px=800, height_px=1100)]

    render_mod.render_pages = fake_render  # type: ignore[attr-defined]

    extract_mod = types.ModuleType("pipeline.extract")

    def fake_extract(
        path: Path, document_id: str, kind: DocKind
    ) -> tuple[list[Fact], list[Evidence]]:
        if "bad" in path.name:
            raise ValueError("Corrupted PDF stream")
        ev = Evidence(
            id=format_evidence_id(document_id, 1),
            document_id=document_id,
            page=1,
            bbox=[0.1, 0.2, 0.5, 0.25],
            raw_text="Chainage KM 12+450 Box Culvert BC-01",
            source="text",
        )
        fact = Fact(
            id=format_fact_id(document_id, 1),
            document_id=document_id,
            kind="structure",
            key="BC-01",
            value="Box Culvert",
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
        obs = Observation(
            id=format_observation_id(target_run_id, 1),
            run_id=target_run_id,
            rule_id="RULE-STR-001",
            category=Category.cross_document,
            severity=Severity.major,
            title="Check Box Culvert BC-01",
            summary="Verify culvert BC-01 against schedule.",
            expected=Value(value="Box Culvert", evidence_ids=list(evidence_by_id.keys())),
            found=Value(value="Box Culvert", evidence_ids=list(evidence_by_id.keys())),
            evidence_ids=list(evidence_by_id.keys()),
            clause_refs=[],
            suggested_action="Confirm BC-01 dimensions.",
            confidence="high",
            context=ObservationContext(structure_id="BC-01", structure_type="Box Culvert"),
            created_at=now_iso(),
        )
        cu = CoverageUnit(
            id=format_coverage_id(good_id, 1),
            run_id=target_run_id,
            document_id=good_id,
            kind="schedule_row",
            ref="BC-01",
            checked=True,
            rules_applied=["RULE-STR-001"],
        )
        return ChecksResult(observations=[obs], coverage_units=[cu])

    checks_mod.run_all = fake_run_all  # type: ignore[attr-defined]

    explain_mod = types.ModuleType("pipeline.explain")

    def fake_enrich(
        obs: Observation,
        facts_by_id: dict[str, Fact],
        evidence_by_id: dict[str, Evidence],
    ) -> Observation:
        raise NotImplementedError("Explain LLM/template not wired yet")

    explain_mod.enrich = fake_enrich  # type: ignore[attr-defined]

    monkeypatch.setitem(sys.modules, "pipeline.ingest", ingest_mod)
    monkeypatch.setitem(sys.modules, "pipeline.render", render_mod)
    monkeypatch.setitem(sys.modules, "pipeline.extract", extract_mod)
    monkeypatch.setitem(sys.modules, "pipeline.checks", checks_mod)
    monkeypatch.setitem(sys.modules, "pipeline.explain", explain_mod)

    process_run(run_id)

    run = client.get(f"/api/runs/{run_id}").json()
    assert run["status"] == "ready"
    assert run["counts"]["major"] == 1
    assert run["coverage_percent"] == 100.0
    assert any("explain" in w for w in run["warnings"])

    good_doc = client.get(f"/api/documents/{good_id}").json()
    bad_doc = client.get(f"/api/documents/{bad_id}").json()
    assert good_doc["status"] == "ready"
    assert bad_doc["status"] == "failed"
    assert "Corrupted PDF stream" in (bad_doc["error"] or "")

    facts = client.get(f"/api/runs/{run_id}/facts?document_id={good_id}").json()
    assert len(facts) == 1

    ev_id = facts[0]["evidence_ids"][0]
    ev_resp = client.get(f"/api/evidence/{ev_id}")
    assert ev_resp.status_code == 200
    assert ev_resp.json()["document_id"] == good_id

    obs_filtered = client.get(f"/api/runs/{run_id}/observations?document_id={good_id}").json()
    assert len(obs_filtered) == 1

    cov = client.get(f"/api/runs/{run_id}/coverage").json()
    assert cov["total"] == 1
    assert cov["checked"] == 1

    recon = client.get(f"/api/runs/{run_id}/reconciliation").json()
    assert len(recon) == 1
    assert recon[0]["key"] == "BC-01"
