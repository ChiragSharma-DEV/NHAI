from __future__ import annotations

import shutil
from pathlib import Path

import pytest

from app.schemas import DocKind, Evidence, Fact
from pipeline.extract import cli, extract_document
from tests.extract.fixtures_builder import FIXTURES_DIR, ensure_fixtures


@pytest.fixture(scope="module")
def fx() -> dict[str, Path]:
    return ensure_fixtures(FIXTURES_DIR)


def _assert_valid_contract(facts: list[Fact], evidence: list[Evidence], doc_id: str, expect_bbox: bool) -> None:
    ev_by_id = {ev.id: ev for ev in evidence}
    assert len(ev_by_id) == len(evidence)
    for i, ev in enumerate(evidence, start=1):
        assert ev.id == f"EV-{doc_id}-{i:05d}"
        assert ev.document_id == doc_id
        assert ev.page >= 1
        if expect_bbox and ev.bbox is not None:
            assert len(ev.bbox) == 4
            x0, y0, x1, y1 = ev.bbox
            assert 0.0 <= x0 <= x1 <= 1.0
            assert 0.0 <= y0 <= y1 <= 1.0
        elif not expect_bbox:
            assert ev.bbox is None

    for i, ft in enumerate(facts, start=1):
        assert ft.id == f"FT-{doc_id}-{i:05d}"
        assert ft.document_id == doc_id
        assert len(ft.evidence_ids) >= 1
        for eid in ft.evidence_ids:
            assert eid in ev_by_id


def test_dpr_extraction_chainages_sections_and_determinism(fx: dict[str, Path]) -> None:
    doc_id = "DOC-aaaa0001"
    facts1, ev1 = extract_document(fx["dpr"], doc_id, DocKind.dpr_report)
    facts2, ev2 = extract_document(fx["dpr"], doc_id, DocKind.dpr_report)

    assert [f.model_dump() for f in facts1] == [f.model_dump() for f in facts2]
    assert [e.model_dump() for e in ev1] == [e.model_dump() for e in ev2]
    _assert_valid_contract(facts1, ev1, doc_id, expect_bbox=True)

    chainage_vals = sorted(f.value for f in facts1 if f.kind == "chainage")
    assert chainage_vals == [0, 12450, 12450, 25500]

    sections = [f for f in facts1 if f.kind == "section"]
    assert any("INTRODUCTION" in str(f.value).upper() for f in sections)
    assert any(f.key == "2.1" for f in sections)

    design_params = {f.key: (f.value, f.unit) for f in facts1 if f.kind == "design_param"}
    assert design_params["design_speed"] == (100.0, "kmph")
    assert design_params["carriageway_width"] == (7.0, "m")


def test_schedule_merged_cell_table_extraction(fx: dict[str, Path]) -> None:
    doc_id = "DOC-aaaa0002"
    facts, evidence = extract_document(fx["schedule_merged"], doc_id, DocKind.schedule)
    _assert_valid_contract(facts, evidence, doc_id, expect_bbox=True)

    table_evs = [e for e in evidence if e.source == "table"]
    assert len(table_evs) == 4
    assert [e.row for e in table_evs] == [0, 1, 2, 3]
    assert all(e.table_id == "p1-t1" for e in table_evs)
    assert all(e.bbox is not None for e in table_evs)
    # Row 2 was vertically merged in cols 0..3
    assert table_evs[2].attrs.get("merged_from_prev_cols") == [0, 1, 2, 3]

    structures = [f for f in facts if f.kind == "structure"]
    assert [s.key for s in structures] == ["MJB-01", "HPC-02"]
    mjb = structures[0]
    assert mjb.attrs["type"] == "Major Bridge"
    assert mjb.attrs["span"]["total_span_m"] == 75.0
    assert mjb.attrs["dimensions"]["width_m"] == 12.0

    # Both rows 1 and 2 emit quantity & unit under MJB-01, plus HPC-02
    quantities = [f for f in facts if f.kind == "quantity"]
    assert [(q.key, q.value, q.unit) for q in quantities] == [
        ("MJB-01", 1200.0, "cum"),
        ("MJB-01", 45.0, "mt"),
        ("HPC-02", 24.0, "rm"),
    ]
    units = [f for f in facts if f.kind == "unit"]
    assert len(units) == 3
    # Merged chainage and span cells in row 2 must not produce duplicate Facts
    assert [f.value for f in facts if f.kind == "chainage"] == [12450, 14200]
    assert [f.value for f in facts if f.kind == "span"] == [75.0, 1.2]


def test_boq_pdf_and_xlsx_extraction(fx: dict[str, Path]) -> None:
    pdf_facts, pdf_evs = extract_document(fx["boq_pdf"], "DOC-aaaa0003", DocKind.boq)
    _assert_valid_contract(pdf_facts, pdf_evs, "DOC-aaaa0003", expect_bbox=True)

    pdf_lines = [f for f in pdf_facts if f.kind == "boq_line"]
    assert len(pdf_lines) == 2
    assert pdf_lines[0].key == "3.01"
    assert pdf_lines[0].attrs["amount"] == 300000.0
    assert pdf_lines[0].unit == "cum"
    pdf_totals = [f for f in pdf_facts if f.kind == "total"]
    assert len(pdf_totals) == 1
    assert pdf_totals[0].value == 900000.0

    xlsx_facts, xlsx_evs = extract_document(fx["boq_xlsx"], "DOC-aaaa0004", DocKind.boq)
    _assert_valid_contract(xlsx_facts, xlsx_evs, "DOC-aaaa0004", expect_bbox=False)
    assert all(e.source == "xlsx" and e.table_id == "BOQ" for e in xlsx_evs)

    xlsx_lines = [f for f in xlsx_facts if f.kind == "boq_line"]
    assert len(xlsx_lines) == 2
    assert xlsx_lines[1].key == "2.01"
    assert xlsx_lines[1].attrs["amount"] == 1200000.0
    assert xlsx_lines[1].unit == "cum"
    xlsx_totals = [f for f in xlsx_facts if f.kind == "total"]
    assert len(xlsx_totals) == 1
    assert xlsx_totals[0].value == 1700000.0


def test_reference_document_clauses_and_title_meta(fx: dict[str, Path]) -> None:
    doc_id = "DOC-aaaa0005"
    facts, evidence = extract_document(fx["reference"], doc_id, DocKind.reference)
    _assert_valid_contract(facts, evidence, doc_id, expect_bbox=True)

    clauses = [f for f in facts if f.kind == "clause_ref"]
    by_key = {c.key: c for c in clauses}
    assert "4.2.1" in by_key
    assert by_key["4.2.1"].value == "Design Speed"
    assert by_key["4.2.1"].attrs["code"] == "IRC:SP:84"
    assert by_key["4.2.1"].attrs["edition"] == "2019"

    assert "Table 4.1" in by_key
    assert "Minimum Design Speed" in str(by_key["Table 4.1"].value)


def test_scanned_page_ocr_unavailable_fallback(fx: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("pipeline.extract.pdf_extract._try_ocr_page", lambda page, dpi=200: None)
    doc_id = "DOC-aaaa0006"
    facts, evidence = extract_document(fx["scanned"], doc_id, DocKind.other)
    _assert_valid_contract(facts, evidence, doc_id, expect_bbox=True)

    assert len(evidence) == 1
    assert evidence[0].source == "ocr"
    assert evidence[0].raw_text == "OCR_UNAVAILABLE"
    assert evidence[0].attrs["no_text_layer"] is True
    assert facts == []


def test_scanned_page_with_ocr_lines_mocked(fx: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "pipeline.extract.pdf_extract._try_ocr_page",
        lambda page, dpi=200: (
            "tesseract",
            [{"text": "VUP-01 AT KM 10+500", "bbox": [0.1, 0.2, 0.8, 0.25], "confidence": 0.92}],
        ),
    )
    doc_id = "DOC-aaaa0007"
    facts, evidence = extract_document(fx["scanned"], doc_id, DocKind.drawing)
    _assert_valid_contract(facts, evidence, doc_id, expect_bbox=True)

    assert len(evidence) == 1
    assert evidence[0].source == "ocr"
    assert evidence[0].attrs["confidence"] == 0.92
    assert any(f.kind == "chainage" and f.value == 10500 for f in facts)
    assert any(f.kind == "structure" and f.key == "VUP-01" for f in facts)


def test_dxf_and_dwg_extraction(fx: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> None:
    dxf_facts, dxf_evs = extract_document(fx["dxf"], "DOC-aaaa0008", DocKind.drawing)
    _assert_valid_contract(dxf_facts, dxf_evs, "DOC-aaaa0008", expect_bbox=False)

    assert all(e.source == "dxf" for e in dxf_evs)
    assert len(dxf_evs) == 3  # 2 TEXT + 1 MTEXT
    assert any(f.kind == "structure" and f.key == "VUP-01" and f.attrs["source"] == "dxf" for f in dxf_facts)
    assert any(f.kind == "structure" and f.key == "MJB-02" and f.attrs["source"] == "dxf" for f in dxf_facts)
    assert sorted(f.value for f in dxf_facts if f.kind == "chainage") == [12450, 18750]
    assert [f.value for f in dxf_facts if f.kind == "span"] == [75.0]

    # DWG without ODAFileConverter on PATH
    monkeypatch.setattr(shutil, "which", lambda name: None)
    dwg_facts, dwg_evs = extract_document(fx["dwg"], "DOC-aaaa0009", DocKind.drawing)
    _assert_valid_contract(dwg_facts, dwg_evs, "DOC-aaaa0009", expect_bbox=False)
    assert len(dwg_facts) == 1
    assert dwg_facts[0].attrs.get("conversion_needed") is True


def test_page_parse_failure_logs_warning_and_emits_evidence(
    fx: dict[str, Path], monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    import pdfplumber.page

    orig_find_tables = pdfplumber.page.Page.find_tables

    def broken_find_tables(self, *args, **kwargs):
        if self.page_number == 1:
            raise RuntimeError("synthetic page crash")
        return orig_find_tables(self, *args, **kwargs)

    monkeypatch.setattr(pdfplumber.page.Page, "find_tables", broken_find_tables)
    with caplog.at_level("WARNING"):
        facts, evidence = extract_document(fx["reference"], "DOC-aaaa0010", DocKind.reference)

    _assert_valid_contract(facts, evidence, "DOC-aaaa0010", expect_bbox=True)
    failed_evs = [e for e in evidence if e.attrs.get("parse_failed") is True]
    assert len(failed_evs) == 1
    assert failed_evs[0].page == 1
    assert "synthetic page crash" in failed_evs[0].attrs["error"]
    assert any("Failed to parse page 1" in rec.message for rec in caplog.records)
    # Page 2 still succeeded!
    assert any(f.kind == "clause_ref" and f.key == "4.2.1" for f in facts)


def test_cli_output(fx: dict[str, Path], capsys: pytest.CaptureFixture[str], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("pipeline.extract.pdf_extract._try_ocr_page", lambda page, dpi=200: None)
    rc = cli.main([str(fx["schedule_merged"])])
    assert rc == 0
    out = capsys.readouterr().out
    assert "Evidence Count:" in out
    assert "Fact Counts by Kind:" in out
    assert "structure:" in out
    assert "Pages Without Text Layer: none" in out

    rc2 = cli.main([str(fx["scanned"])])
    assert rc2 == 0
    out2 = capsys.readouterr().out
    assert "Pages Without Text Layer: 1" in out2


def test_doc_kind_and_boq_total_type_attrs(fx: dict[str, Path], monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("pipeline.extract.pdf_extract._try_ocr_page", lambda page, dpi=200: None)
    cases = [
        (fx["dpr"], DocKind.dpr_report),
        (fx["schedule_merged"], DocKind.schedule),
        (fx["boq_pdf"], DocKind.boq),
        (fx["boq_xlsx"], DocKind.boq),
        (fx["reference"], DocKind.reference),
        (fx["scanned"], DocKind.other),
        (fx["dxf"], DocKind.drawing),
    ]
    for path, dk in cases:
        facts, evs = extract_document(path, "DOC-aaaa0011", dk)
        assert evs
        assert all(e.attrs.get("doc_kind") == dk.value for e in evs)
        assert all(f.attrs.get("doc_kind") == dk.value for f in facts)
        if dk == DocKind.boq:
            totals = [f for f in facts if f.kind == "total"]
            assert totals
            assert all(t.attrs.get("total_type") == "boq" for t in totals)


def test_borderless_pipe_schedule_and_title_only_reference_pdf(tmp_path: Path) -> None:
    from reportlab.pdfgen import canvas

    from pipeline.graph.builder import infer_doc_role_for_fact

    sched_pdf = tmp_path / "pipe_schedule.pdf"
    cs = canvas.Canvas(str(sched_pdf))
    cs.setPageSize((595, 842))
    cs.drawString(50, 760, "SCHEDULE OF STRUCTURES")
    cs.drawString(50, 740, "Structure ID | Chainage | Type | Span")
    cs.drawString(50, 720, "MJB-01 | KM 12+450 | Major Bridge | 3 x 25 m")
    cs.drawString(50, 700, "BC-02 | KM 15+300 | Box Culvert | 2 x 4.0 x 3.0 m")
    cs.showPage()
    cs.save()

    s_facts, s_evs = extract_document(sched_pdf, "DOC-aaaa0012", DocKind.schedule)
    _assert_valid_contract(s_facts, s_evs, "DOC-aaaa0012", expect_bbox=True)
    ev_map = {e.id: e for e in s_evs}
    assert all(infer_doc_role_for_fact(f, ev_map) == "schedule" for f in s_facts)
    assert {f.key for f in s_facts if f.kind == "structure"} == {"MJB-01", "BC-02"}
    assert any(f.kind == "span" and f.attrs.get("structure_id") == "MJB-01" and f.value == 75.0 for f in s_facts)
    assert any(f.kind == "dimension" and f.attrs.get("structure_id") == "BC-02" for f in s_facts)

    ref_pdf = tmp_path / "IRC_SP_84_2019.pdf"
    cr = canvas.Canvas(str(ref_pdf))
    cr.setPageSize((595, 842))
    cr.drawString(50, 760, "IRC:SP:84-2019 Manual of Specifications and Standards")
    cr.showPage()
    cr.save()

    r_facts, r_evs = extract_document(ref_pdf, "DOC-aaaa0013", DocKind.reference)
    _assert_valid_contract(r_facts, r_evs, "DOC-aaaa0013", expect_bbox=True)
    r_ev_map = {e.id: e for e in r_evs}
    assert len(r_facts) == 1
    assert r_facts[0].kind == "clause_ref"
    assert r_facts[0].attrs["code"] == "IRC:SP:84"
    assert r_facts[0].attrs["edition"] == "2019"
    assert r_facts[0].attrs["doc_kind"] == "reference"
    assert infer_doc_role_for_fact(r_facts[0], r_ev_map) == "reference"


def test_dpr_prose_clause_span_dimension_quantity_and_linked_structures(tmp_path: Path) -> None:
    from reportlab.pdfgen import canvas

    dpr_pdf = tmp_path / "dpr_prose.pdf"
    c = canvas.Canvas(str(dpr_pdf))
    c.setPageSize((595, 842))
    c.drawString(50, 760, "1. Salient Features")
    c.drawString(50, 740, "Design speed is 100 kmph as per Clause 4.2 of IRC:SP:84-2014 and MoRTH 5th Revision (2013).")
    c.drawString(50, 720, "Corridor includes 12 Hume Pipe Culverts and 4 Minor Bridges along the stretch.")
    c.drawString(50, 700, "Major Bridge MJB-01 at KM 12+450 has span arrangement 3 x 25 m.")
    c.drawString(50, 680, "Box Culvert BC-02 is proposed at KM 15+300 with 2 x 4.0 x 3.0 m vent.")
    c.drawString(50, 660, "Minor Bridge MNB-03 is proposed")
    c.drawString(50, 645, "at KM 18+200 with 2 spans of 15 m.")
    c.showPage()
    c.save()

    facts, evs = extract_document(dpr_pdf, "DOC-aaaa0014", DocKind.dpr_report)
    _assert_valid_contract(facts, evs, "DOC-aaaa0014", expect_bbox=True)

    clauses = [f for f in facts if f.kind == "clause_ref"]
    assert any(cl.attrs.get("code") == "IRC:SP:84" and cl.attrs.get("edition") == "2014" and cl.attrs.get("clause") == "4.2" for cl in clauses)
    assert any(cl.attrs.get("code") == "MoRTH" and "2013" in str(cl.attrs.get("edition")) for cl in clauses)
    assert not any(str(cl.attrs.get("code", "")).startswith("IS:100") for cl in clauses)

    qtys = {f.key: f for f in facts if f.kind == "quantity"}
    assert set(qtys.keys()) == {"Hume Pipe Culvert", "Minor Bridge"}
    assert qtys["Hume Pipe Culvert"].value == 12.0
    assert qtys["Minor Bridge"].value == 4.0

    spans = {f.attrs.get("structure_id"): f for f in facts if f.kind == "span"}
    assert spans["MJB-01"].value == 75.0
    assert spans["MNB-03"].value == 30.0

    dims = {f.attrs.get("structure_id"): f for f in facts if f.kind == "dimension"}
    assert "BC-02" in dims
    assert dims["BC-02"].attrs.get("cells") == 2

    chainages = {f.key: f for f in facts if f.kind == "chainage"}
    assert chainages["KM 12+450"].attrs.get("structure_id") == "MJB-01"
    assert chainages["KM 15+300"].attrs.get("structure_id") == "BC-02"
    assert chainages["KM 18+200"].attrs.get("structure_id") == "MNB-03"


def test_mixed_text_and_scanned_page_emits_ocr_unavailable(
    fx: dict[str, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import pymupdf

    monkeypatch.setattr("pipeline.extract.pdf_extract._try_ocr_page", lambda page, dpi=200: None)
    mixed_pdf = tmp_path / "mixed.pdf"
    doc = pymupdf.open(str(fx["dpr"]))
    scan_doc = pymupdf.open(str(fx["scanned"]))
    doc.insert_pdf(scan_doc)
    doc.save(str(mixed_pdf))
    doc.close()
    scan_doc.close()

    facts, evs = extract_document(mixed_pdf, "DOC-aaaa0015", DocKind.dpr_report)
    _assert_valid_contract(facts, evs, "DOC-aaaa0015", expect_bbox=True)
    scan_evs = [e for e in evs if e.raw_text == "OCR_UNAVAILABLE"]
    assert len(scan_evs) == 1
    assert scan_evs[0].page == 2
    assert scan_evs[0].source == "ocr"
    assert scan_evs[0].attrs["unreadable_scan"] is True
    assert scan_evs[0].attrs["doc_kind"] == "dpr_report"


def test_xlsx_trailing_empty_rows_and_merged_cells(tmp_path: Path) -> None:
    import openpyxl

    wb_path = tmp_path / "sparse_merged.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Schedule"
    ws.append(["Structure ID", "Type of Structure", "Chainage", "Span Arrangement"])
    ws.append(["MNB-01", "Minor Bridge", "KM 10+200", "2 x 12.0 m"])
    ws.append([None, "Minor Bridge", "KM 10+220", "1 x 12.0 m"])
    ws.merge_cells("A2:A3")
    # Simulate trailing empty formatted cell far down the sheet
    ws.cell(row=5000, column=1, value=None)
    wb.save(wb_path)
    wb.close()

    facts, evs = extract_document(wb_path, "DOC-aaaa0016", DocKind.schedule)
    _assert_valid_contract(facts, evs, "DOC-aaaa0016", expect_bbox=False)
    assert len(evs) == 3
    structures = [f for f in facts if f.kind == "structure"]
    assert len(structures) == 1
    assert structures[0].key == "MNB-01"
    spans = [f for f in facts if f.kind == "span"]
    assert len(spans) == 2
    assert all(s.attrs.get("structure_id") == "MNB-01" for s in spans)


def test_xlsx_stops_after_200_empty_rows_with_1m_formatting(tmp_path: Path) -> None:
    import time
    import openpyxl

    wb_path = tmp_path / "formatted_1m.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "HCR "
    ws.append(["Item Code", "Description", "Unit", "Qty", "Rate", "Amount"])
    for r in range(2, 21):
        ws.append([f"1.{r:02d}", f"Curve item {r}", "rm", 10, 100, 1000])
    # Materialize formatted empty rows after row 20 and declare formatting out to row 1,048,000
    for r in range(21, 300):
        ws.cell(row=r, column=1).number_format = "0.00"
    ws.cell(row=1_048_000, column=1).number_format = "0.00"
    assert ws.max_row == 1_048_000
    wb.save(wb_path)
    wb.close()

    t0 = time.monotonic()
    facts, evs = extract_document(wb_path, "DOC-aaaa0017", DocKind.boq)
    elapsed = time.monotonic() - t0

    assert elapsed < 10.0
    _assert_valid_contract(facts, evs, "DOC-aaaa0017", expect_bbox=False)
    assert len(evs) == 20
    assert evs[-1].attrs["last_non_empty_row"] == 20
    assert all(not e.attrs.get("partial") for e in evs)


def test_xlsx_warns_and_marks_partial_on_data_after_500_row_gap(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    import openpyxl
    from pipeline.coverage.tracker import CoverageTracker, build_coverage_units

    wb_path = tmp_path / "gap_500.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "GappedSheet"
    ws.append(["Item Code", "Description", "Unit", "Qty", "Rate", "Amount"])
    for r in range(2, 21):
        ws.append([f"2.{r:02d}", f"Item {r}", "cum", 5, 200, 1000])
    # Leave a 500-row empty gap (rows 21..520), then write data at rows 521..525
    for r in range(521, 526):
        row_vals = [f"9.{r}", f"Trailing item {r}", "cum", 1, 500, 500]
        for c_idx, val in enumerate(row_vals, start=1):
            ws.cell(row=r, column=c_idx, value=val)
    wb.save(wb_path)
    wb.close()

    with caplog.at_level("WARNING"):
        facts, evs = extract_document(wb_path, "DOC-aaaa0018", DocKind.boq)

    _assert_valid_contract(facts, evs, "DOC-aaaa0018", expect_bbox=False)
    # 20 read rows + 1 partial-read marker evidence
    read_evs = [e for e in evs if not e.attrs.get("partial")]
    partial_evs = [e for e in evs if e.attrs.get("partial") is True]
    assert len(read_evs) == 20
    assert read_evs[-1].attrs["last_non_empty_row"] == 20
    assert len(partial_evs) == 1
    assert partial_evs[0].attrs["skipped_row_range"] == [221, 525]

    warn_msgs = [rec.message for rec in caplog.records if rec.levelname == "WARNING"]
    assert any("GappedSheet" in m and "221-525" in m for m in warn_msgs)

    units = build_coverage_units(
        facts,
        {e.id: e for e in evs},
        run_id="RUN-TEST0001",
        tracker=CoverageTracker(),
    )
    partial_units = [u for u in units if "GappedSheet" in u.ref and "partially read" in u.ref]
    assert len(partial_units) == 1
    assert partial_units[0].checked is False
    assert partial_units[0].unchecked_reason == "parse_failed"


def test_drawing_pdf_skips_pdfplumber_find_tables(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import pdfplumber
    import pdfplumber.page
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle

    drg_pdf = tmp_path / "drawing_plan.pdf"
    doc = SimpleDocTemplate(str(drg_pdf))
    tbl = Table([["Structure", "Chainage"], ["VUP-01", "KM 12+450"]])
    tbl.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.75, colors.black)]))
    doc.build([tbl])

    def fail_if_called(*args, **kwargs):
        raise AssertionError("pdfplumber should not be called for DocKind.drawing")

    monkeypatch.setattr(pdfplumber, "open", fail_if_called)
    monkeypatch.setattr(pdfplumber.page.Page, "find_tables", fail_if_called)

    facts, evs = extract_document(drg_pdf, "DOC-aaaa0019", DocKind.drawing)
    _assert_valid_contract(facts, evs, "DOC-aaaa0019", expect_bbox=True)
    assert evs
    assert all(e.source != "table" for e in evs)
    assert any(f.kind == "structure" and f.key == "VUP-01" for f in facts)
    assert any(f.kind == "chainage" and f.value == 12450 for f in facts)


def test_plumber_close_error_logs_and_keeps_facts(
    fx: dict[str, Path], monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    import pdfplumber.pdf
    from pipeline.coverage.tracker import CoverageTracker, build_coverage_units, summarize_coverage

    def broken_close(self):
        raise RuntimeError("close failed intentionally")

    monkeypatch.setattr(pdfplumber.pdf.PDF, "close", broken_close)
    with caplog.at_level("WARNING"):
        facts, evs = extract_document(fx["schedule_merged"], "DOC-aaaa0020", DocKind.schedule)

    _assert_valid_contract(facts, evs, "DOC-aaaa0020", expect_bbox=True)
    assert any(f.kind == "structure" and f.key == "MJB-01" for f in facts)
    assert any("Failed to close pdfplumber document" in rec.message for rec in caplog.records)

    partial_evs = [e for e in evs if e.attrs.get("partial") is True]
    partial_facts = [f for f in facts if f.attrs.get("partial") is True]
    assert len(partial_evs) == 1
    assert len(partial_facts) == 1
    assert "close failed intentionally" in partial_evs[0].attrs["warning"]
    assert "close failed intentionally" in partial_facts[0].attrs["warning"]

    tracker = CoverageTracker()
    for f in facts:
        if f.kind != "section":
            tracker.mark_checked(f.id, "R-TEST")
    units = build_coverage_units(facts, {e.id: e for e in evs}, run_id="RUN-CLOSE", tracker=tracker)
    summary = summarize_coverage(units, {"DOC-aaaa0020": "technical_schedule.pdf"})
    assert summary.percent < 100.0
    assert any(
        u.unchecked_reason == "parse_failed" and "partially read" in u.ref
        for u in summary.unchecked
    )


def test_document_timeout_and_exception_mark_parse_failed_and_continue(
    fx: dict[str, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import threading
    import pipeline.extract as extract_pkg

    unblock = threading.Event()
    orig_sync = extract_pkg._extract_document_sync

    def guarded_sync(path: Path, document_id: str, kind: DocKind):
        if path.name == "slow_doc.pdf":
            unblock.wait(timeout=2.0)
            return [], []
        if path.name == "crash_doc.pdf":
            raise RuntimeError("corrupt PDF stream")
        return orig_sync(path, document_id, kind)

    monkeypatch.setattr(extract_pkg, "_extract_document_sync", guarded_sync)

    slow_pdf = tmp_path / "slow_doc.pdf"
    slow_pdf.write_bytes(b"%PDF-1.4")
    crash_pdf = tmp_path / "crash_doc.pdf"
    crash_pdf.write_bytes(b"%PDF-1.4")

    docs = [
        (slow_pdf, "DOC-aaaa0021", DocKind.dpr_report, 0.05),
        (crash_pdf, "DOC-aaaa0022", DocKind.schedule, 900.0),
        (fx["dxf"], "DOC-aaaa0023", DocKind.drawing, 900.0),
    ]
    results = [extract_pkg.extract_document(p, did, dk, timeout_seconds=to) for p, did, dk, to in docs]
    unblock.set()

    slow_facts, slow_evs = results[0]
    assert slow_facts == []
    assert len(slow_evs) == 1
    assert slow_evs[0].attrs["parse_failed"] is True
    assert slow_evs[0].attrs["timed_out"] is True
    assert "timed out" in slow_evs[0].attrs["reason"].lower()

    crash_facts, crash_evs = results[1]
    assert crash_facts == []
    assert len(crash_evs) == 1
    assert crash_evs[0].attrs["parse_failed"] is True
    assert crash_evs[0].attrs["timed_out"] is False
    assert "corrupt PDF stream" in crash_evs[0].attrs["reason"]

    ok_facts, ok_evs = results[2]
    assert any(f.kind == "structure" and f.key == "VUP-01" for f in ok_facts)
    assert len(ok_evs) == 3


def test_serial_header_maps_to_serial_not_item_code(tmp_path: Path) -> None:
    import openpyxl

    wb_path = tmp_path / "boq_serial.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Estimate"
    ws.append(["Sr. No.", "Description", "Unit", "Qty", "Rate", "Amount"])
    ws.append([1, "Earthwork in excavation", "cum", 100, 200, 20000])
    ws.append([2, "Granular sub-base", "cum", 50, 1200, 60000])

    ws2 = wb.create_sheet("WithCode")
    ws2.append(["S. No.", "Item Code", "Description", "Unit", "Qty", "Rate", "Amount"])
    ws2.append([1, "3.01", "Dense Bituminous Macadam", "cum", 20, 6500, 130000])
    wb.save(wb_path)
    wb.close()

    facts, evs = extract_document(wb_path, "DOC-aaaa0024", DocKind.boq)
    _assert_valid_contract(facts, evs, "DOC-aaaa0024", expect_bbox=False)

    boq_lines = [f for f in facts if f.kind == "boq_line"]
    assert len(boq_lines) == 3

    # First two lines only had Sr. No. -> serial field set, item_code is None, key is not '1'/'2'
    assert boq_lines[0].attrs["serial"] == "1"
    assert boq_lines[0].attrs["item_code"] is None
    assert boq_lines[0].key == "Estimate:r1"
    assert boq_lines[1].attrs["serial"] == "2"
    assert boq_lines[1].attrs["item_code"] is None
    assert boq_lines[1].key == "Estimate:r2"

    # Third line had both S. No. and Item Code
    assert boq_lines[2].attrs["serial"] == "1"
    assert boq_lines[2].attrs["item_code"] == "3.01"
    assert boq_lines[2].key == "3.01"


def test_structure_id_context_title_block_appendix_and_boundaries(tmp_path: Path) -> None:
    from reportlab.pdfgen import canvas
    from pipeline.extract.patterns import extract_structure_ids

    # Token-boundary, phrase rejection, and context unit checks
    assert extract_structure_ids("B-10 KRISHNA IND. ESTATE, OPP.") == []
    assert extract_structure_ids("Typical Cross Section in Appendix B-1 at KM 12+450") == []
    assert extract_structure_ids("Culvert details in Annexure B-1 and Schedule C-2 at KM 5+000") == []
    assert extract_structure_ids("NH-753B-10 bridge at KM 10+000") == []
    assert extract_structure_ids("Bridge B-10.5 at KM 10+000") == []
    assert extract_structure_ids("Standalone B-10 without context") == []
    assert extract_structure_ids("Minor Bridge B-10 proposed") == ["B-10"]
    assert extract_structure_ids("Culvert C-04 at Ch. 4+200") == ["C-04"]
    assert extract_structure_ids("Structure VUP-02") == ["VUP-02"]

    # Drawing PDF check: title-block B-10 rejected even when page has valid structures/chainages
    pdf_path = tmp_path / "drawing_context.pdf"
    c = canvas.Canvas(str(pdf_path))
    c.setPageSize((595, 842))
    c.drawString(50, 760, "Major Bridge MJB-01 at KM 12+450")
    c.drawString(50, 740, "See Appendix B-1 for culvert details at KM 14+000")
    c.drawString(50, 120, "B-10 KRISHNA IND. ESTATE, OPP. BRIDGE ROAD")
    c.showPage()
    c.save()

    facts, evs = extract_document(pdf_path, "DOC-aaaa0025", DocKind.drawing)
    _assert_valid_contract(facts, evs, "DOC-aaaa0025", expect_bbox=True)
    structs = [f.key for f in facts if f.kind == "structure"]
    assert structs == ["MJB-01"]


def test_malformed_mupdf_warning_marks_page_parse_failed_in_coverage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import pymupdf
    from reportlab.pdfgen import canvas
    from pipeline.coverage.tracker import CoverageTracker, build_coverage_units

    pdf_path = tmp_path / "malformed_clip.pdf"
    c = canvas.Canvas(str(pdf_path))
    c.setPageSize((595, 842))
    c.drawString(50, 760, "Alignment at KM 12+450")
    c.showPage()
    c.drawString(50, 760, "SERVICE ROAD PLAN AND PROFILE")
    c.showPage()
    c.save()

    warn_buf = {"msg": ""}
    orig_get_drawings = pymupdf.Page.get_drawings

    def fake_warnings(reset: bool = False) -> str:
        val = warn_buf["msg"]
        if reset:
            warn_buf["msg"] = ""
        return val

    def fake_get_drawings(self, *args, **kwargs):
        out = orig_get_drawings(self, *args, **kwargs)
        if self.number == 0:
            warn_buf["msg"] = "invalid marked content sequence / clip nesting"
        return out

    monkeypatch.setattr(pymupdf.TOOLS, "mupdf_warnings", fake_warnings)
    monkeypatch.setattr(pymupdf.Page, "get_drawings", fake_get_drawings)

    facts, evs = extract_document(pdf_path, "DOC-aaaa0026", DocKind.drawing)
    _assert_valid_contract(facts, evs, "DOC-aaaa0026", expect_bbox=True)
    p1_evs = [e for e in evs if e.page == 1]
    p2_evs = [e for e in evs if e.page == 2]
    assert p1_evs and all(e.attrs.get("parse_failed") is True for e in p1_evs)
    assert p2_evs and all(not e.attrs.get("parse_failed") for e in p2_evs)

    units = build_coverage_units(facts, {e.id: e for e in evs}, run_id="RUN-MAL", tracker=CoverageTracker())
    assert len(units) == 1
    assert units[0].checked is False
    assert units[0].unchecked_reason == "parse_failed"


def test_malformed_empty_text_blocks_marks_page_parse_failed_in_coverage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import pymupdf
    from reportlab.pdfgen import canvas
    from pipeline.coverage.tracker import CoverageTracker, build_coverage_units

    pdf_path = tmp_path / "exploded_tcs.pdf"
    c = canvas.Canvas(str(pdf_path))
    c.setPageSize((595, 842))
    c.drawString(50, 760, "TYPICAL CROSS SECTION")
    c.showPage()
    c.save()

    orig_get_text = pymupdf.Page.get_text

    def fake_get_text(self, option="text", *args, **kwargs):
        if option == "dict":
            res = orig_get_text(self, option, *args, **kwargs)
            res["blocks"].append(
                {
                    "type": 0,
                    "number": 99,
                    "flags": 0,
                    "bbox": (2147483520.0, 2147483520.0, -2147483648.0, -2147483648.0),
                    "lines": [],
                }
            )
            return res
        return orig_get_text(self, option, *args, **kwargs)

    monkeypatch.setattr(pymupdf.Page, "get_text", fake_get_text)

    facts, evs = extract_document(pdf_path, "DOC-aaaa0027", DocKind.drawing)
    _assert_valid_contract(facts, evs, "DOC-aaaa0027", expect_bbox=True)
    assert facts == []
    assert any(e.attrs.get("parse_failed") is True and e.attrs.get("malformed_text_blocks") == 1 for e in evs)

    units = build_coverage_units(facts, {e.id: e for e in evs}, run_id="RUN-TCS", tracker=CoverageTracker())
    assert len(units) == 1
    assert units[0].checked is False
    assert units[0].unchecked_reason == "parse_failed"
