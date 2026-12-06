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
