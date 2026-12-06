"""Tests for QA seeded error generator and evaluation scoring harness."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import ezdxf
import openpyxl
from reportlab.pdfgen import canvas

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from eval.run_eval import (  # noqa: E402
    evaluate_observations,
    partition_unlabelled_drawing_observations,
    render_report_markdown,
    verify_b1_observations,
)
from eval.seeded.make_seeded import generate_seeded_pack  # noqa: E402


def _build_synthetic_sample(sample_dir: Path) -> None:
    sample_dir.mkdir(parents=True, exist_ok=True)

    # 1. DPR Report PDF
    dpr_pdf = sample_dir / "NH44_DPR_Main_Report.pdf"
    c = canvas.Canvas(str(dpr_pdf))
    c.setPageSize((595, 842))
    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, 780, "DETAILED PROJECT REPORT - NH-44 FOUR LANING")
    c.setFont("Helvetica", 11)
    c.drawString(50, 740, "1. Salient Features and Geometric Standards")
    c.drawString(50, 715, "Design speed 100 kmph and carriageway width 7.5 m as per IRC:SP:84-2019.")
    c.drawString(50, 690, "Total cross-drainage includes 12 Hume Pipe Culverts and 4 Minor Bridges.")
    c.drawString(50, 665, "Major Bridge MJB-01 at KM 12+450 has span arrangement 3 x 25 m.")
    c.drawString(50, 640, "Box Culvert BC-02 is proposed at KM 15+300 with 2 x 4.0 x 3.0 m vent.")
    c.showPage()
    c.save()

    # 2. Technical Schedule PDF
    sched_pdf = sample_dir / "Schedule_of_Structures.pdf"
    cs = canvas.Canvas(str(sched_pdf))
    cs.setPageSize((595, 842))
    cs.setFont("Helvetica-Bold", 13)
    cs.drawString(50, 780, "SCHEDULE OF STRUCTURES")
    cs.setFont("Helvetica", 10)
    cs.drawString(50, 740, "Structure ID | Chainage | Type | Span")
    cs.drawString(50, 720, "MJB-01 | KM 12+450 | Major Bridge | 3 x 25 m")
    cs.drawString(50, 700, "BC-02 | KM 15+300 | Box Culvert | 2 x 4.0 x 3.0 m")
    cs.showPage()
    cs.save()

    # 3. Reference PDF (should remain untouched)
    ref_pdf = sample_dir / "IRC_SP_84_2019.pdf"
    cr = canvas.Canvas(str(ref_pdf))
    cr.setPageSize((595, 842))
    cr.setFont("Helvetica", 11)
    cr.drawString(50, 780, "IRC:SP:84-2019 Manual of Specifications and Standards")
    cr.showPage()
    cr.save()

    # 4. XLSX BOQ with two sheets and formula totals
    boq_xlsx = sample_dir / "BOQ_Estimate.xlsx"
    wb = openpyxl.Workbook()
    ws1 = wb.active
    ws1.title = "Earthwork"
    ws1.append(["Item Code", "Description", "Quantity", "Unit", "Rate", "Amount"])
    ws1.append(["EW-01", "Clearing and Grubbing", 100, "ha", 50000, 5000000])
    ws1.append(["EW-02", "Excavation in Ordinary Soil", 2000, "cum", 250, 500000])
    ws1.append(["EW-03", "Embankment Construction", 3000, "cum", 400, 1200000])
    ws1.append(["", "Sub Total Earthwork", "", "", "", 6700000])

    ws2 = wb.create_sheet("Structures")
    ws2.append(["Item Code", "Description", "Quantity", "Unit", "Rate", "Amount"])
    ws2.append(["ST-01", "PCC M15 Grade Concrete", 500, "cum", 5200, 2600000])
    ws2.append(["ST-02", "HYSD Reinforcement Steel", 120, "MT", 68000, 8160000])
    ws2.append(["", "Grand Total", "", "", "", 10760000])
    wb.save(boq_xlsx)

    # 5. DXF Drawing
    drg_dxf = sample_dir / "GAD_Structures.dxf"
    dxf_doc = ezdxf.new("R2010")
    msp = dxf_doc.modelspace()
    msp.add_text("MJB-01 KM 12+450 3x25m", dxfattribs={"insert": (10, 20)})
    msp.add_text("BC-02 KM 15+300", dxfattribs={"insert": (10, 40)})
    dxf_doc.saveas(str(drg_dxf))


def test_make_seeded_generates_all_nine_error_types(tmp_path: Path) -> None:
    sample_dir = tmp_path / "sample"
    seeded_dir = tmp_path / "seeded"
    gt_path = tmp_path / "ground_truth.json"
    _build_synthetic_sample(sample_dir)

    result = generate_seeded_pack(
        sample_dir=sample_dir,
        output_dir=seeded_dir,
        ground_truth_path=gt_path,
    )
    assert gt_path.exists()
    errors = result["errors"]
    types = {e["type"] for e in errors}
    expected_types = {
        "chainage_typo",
        "structure_count_mismatch",
        "span_mismatch",
        "boq_line_arithmetic",
        "boq_total_mismatch",
        "boq_duplicate_code",
        "unit_mismatch",
        "superseded_code_citation",
        "struct_missing_in_drawing",
    }
    assert types == expected_types
    assert len(errors) == 9

    # Validate required schema keys on every entry
    required_keys = {
        "error_id",
        "type",
        "document",
        "page",
        "expected_rule_id",
        "expected_severity",
        "description",
    }
    for entry in errors:
        assert required_keys.issubset(entry.keys())
        assert isinstance(entry["page"], int) and entry["page"] >= 1

    # Reference file must be byte-identical
    assert (seeded_dir / "IRC_SP_84_2019.pdf").read_bytes() == (sample_dir / "IRC_SP_84_2019.pdf").read_bytes()

    # DXF label for MJB-01 was removed
    dxf_doc = ezdxf.readfile(str(seeded_dir / "GAD_Structures.dxf"))
    texts = [e.dxf.text for e in dxf_doc.modelspace() if e.dxftype() == "TEXT"]
    assert not any("MJB-01" in t for t in texts)


def test_run_eval_scoring_exact_fallback_miss_and_fp() -> None:
    seeded = [
        {
            "error_id": "ERR-001",
            "type": "chainage_typo",
            "document": "dpr.pdf",
            "page": 1,
            "expected_rule_id": "P1-CHAINAGE-MISMATCH",
            "expected_category": "cross_document",
            "expected_severity": "minor",
            "description": "Chainage typo",
        },
        {
            "error_id": "ERR-002",
            "type": "unit_mismatch",
            "document": "boq.xlsx",
            "page": 1,
            "expected_rule_id": "P1-UNIT-MISMATCH",
            "expected_category": "arithmetic",
            "expected_severity": "minor",
            "description": "Unit mismatch",
        },
        {
            "error_id": "ERR-003",
            "type": "struct_missing_in_drawing",
            "document": "drg.dxf",
            "page": 1,
            "expected_rule_id": "P1-STRUCT-MISSING-IN-DRAWING",
            "expected_category": "cross_document",
            "expected_severity": "critical",
            "description": "Missing drawing label",
        },
    ]
    observations = [
        {
            "id": "OBS-1",
            "rule_id": "P1-CHAINAGE-MISMATCH",
            "category": "cross_document",
            "severity": "minor",
            "title": "Chainage mismatch",
            "summary": "Diff > 10m",
            "evidence_ids": [],
            "context": {},
        },
        {
            "id": "OBS-2",
            "rule_id": "P2-CUSTOM-UNIT-CHECK",
            "category": "arithmetic",
            "severity": "minor",
            "title": "Fallback unit check",
            "summary": "Unit changed",
            "evidence_ids": [],
            "context": {},
        },
        {
            "id": "OBS-3",
            "rule_id": "P4-MISSING-OPTIONAL-SECTION",
            "category": "completeness",
            "severity": "advisory",
            "title": "Spurious finding",
            "summary": "Unrelated",
            "evidence_ids": [],
            "context": {},
        },
    ]
    metrics = evaluate_observations(seeded, observations)
    assert metrics["matched_exact"] == 1
    assert metrics["matched_fallback"] == 1
    assert metrics["misses_count"] == 1
    assert metrics["false_positives_count"] == 1
    assert metrics["recall_overall"] == round(2 / 3, 4)
    assert metrics["recall_exact_only"] == round(1 / 3, 4)
    assert metrics["precision"] == round(2 / 3, 4)
    assert metrics["recall_by_severity"]["minor"]["recall"] == 1.0
    assert metrics["recall_by_severity"]["critical"]["recall"] == 0.0

    md = render_report_markdown(
        {
            "generated_at": "2026-12-06T00:00:00Z",
            "status": "completed",
            "metrics": metrics,
        }
    )
    assert "fallback_category_severity" in md
    assert "OBS-3" in md
    assert "ERR-003" in md


def test_partition_unlabelled_drawings_and_b1_check() -> None:
    observations = [
        {"id": "OBS-1", "rule_id": "P1-STRUCT-MISSING-IN-DRAWING", "severity": "critical", "title": "Structure B-1 missing from drawings", "evidence_ids": ["EV-1"]},
        {"id": "OBS-2", "rule_id": "P1-SPAN-DIM-MISMATCH", "severity": "major", "title": "Span mismatch on drawing", "evidence_ids": ["EV-2"]},
        {"id": "OBS-3", "rule_id": "P1-STRUCT-MISSING-IN-SCHEDULE", "severity": "critical", "title": "Drawing struct missing", "evidence_ids": ["EV-3"]},
    ]
    ev_meta = {
        "EV-1": ("Schedule B (NH-753B).pdf", 3),
        "EV-2": ("NH 753B - Plan & Profile.pdf", 4),
        "EV-3": ("Netrang Road Furniture Drawing.pdf", 1),
    }
    observations.append(
        {
            "id": "OBS-4",
            "rule_id": "P1-STRUCT-MISSING-IN-SCHEDULE",
            "severity": "critical",
            "title": "Cross-doc drawing struct missing",
            "evidence_ids": ["EV-3", "EV-1"],
        }
    )
    scored, unlabelled = partition_unlabelled_drawing_observations(observations, ev_meta)
    assert [o["id"] for o in scored] == ["OBS-1"]
    assert [o["id"] for o in unlabelled] == ["OBS-2", "OBS-3", "OBS-4"]

    b1 = verify_b1_observations(observations)
    assert b1["present"] is True
    assert b1["count"] == 1
    assert b1["observations"][0]["observation_id"] == "OBS-1"

