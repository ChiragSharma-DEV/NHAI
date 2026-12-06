from __future__ import annotations

from pathlib import Path

from app.schemas import DocKind
from pipeline.ingest import classify
from pipeline.render import render_pages
from tests.extract.fixtures_builder import ensure_fixtures


def test_classify_all_fixture_kinds(tmp_path: Path) -> None:
    fx = ensure_fixtures(tmp_path / "fixtures")
    assert classify(fx["dpr"]) == DocKind.dpr_report
    assert classify(fx["schedule_merged"]) == DocKind.schedule
    assert classify(fx["boq_pdf"]) == DocKind.boq
    assert classify(fx["boq_xlsx"]) == DocKind.boq
    assert classify(fx["reference"]) == DocKind.reference
    assert classify(fx["dxf"]) == DocKind.drawing
    assert classify(fx["dwg"]) == DocKind.drawing


def test_classify_by_content_when_filename_is_generic(tmp_path: Path) -> None:
    fx = ensure_fixtures(tmp_path / "fixtures")
    generic_ref = tmp_path / "doc_a.pdf"
    generic_ref.write_bytes(fx["reference"].read_bytes())
    assert classify(generic_ref) == DocKind.reference

    generic_boq = tmp_path / "doc_b.pdf"
    generic_boq.write_bytes(fx["boq_pdf"].read_bytes())
    assert classify(generic_boq) == DocKind.boq


def test_render_pages_pdf_and_non_pdf(tmp_path: Path) -> None:
    fx = ensure_fixtures(tmp_path / "fixtures")
    out_dir = tmp_path / "rendered"
    pages = render_pages(fx["reference"], document_id="DOC-11112222", out_dir=out_dir, dpi=100)
    assert len(pages) == 2
    assert [p.no for p in pages] == [1, 2]
    assert all(p.width_px > 0 and p.height_px > 0 for p in pages)
    assert (out_dir / "1.png").exists()
    assert (out_dir / "2.png").exists()

    xlsx_pages = render_pages(fx["boq_xlsx"], document_id="DOC-33334444", out_dir=tmp_path / "xlsx_out")
    assert xlsx_pages == []
