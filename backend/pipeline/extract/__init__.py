from __future__ import annotations

import logging
from pathlib import Path

from app.schemas import DocKind, Evidence, Fact
from pipeline.extract.cad_extract import extract_dwg, extract_dxf
from pipeline.extract.ids import IdGenerator
from pipeline.extract.pdf_extract import extract_pdf
from pipeline.extract.xlsx_extract import extract_csv, extract_xlsx

logger = logging.getLogger(__name__)


def extract_document(
    path: Path,
    document_id: str,
    kind: DocKind,
) -> tuple[list[Fact], list[Evidence]]:
    """Extract structured Facts and grounded Evidence from a DPR pack document."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(f"Document not found: {path}")

    id_gen = IdGenerator(document_id)
    ext = path.suffix.lower()

    if ext == ".dxf":
        facts, evidence = extract_dxf(path, document_id=document_id, id_gen=id_gen, kind=kind)
    elif ext == ".dwg":
        facts, evidence = extract_dwg(path, document_id=document_id, id_gen=id_gen, kind=kind)
    elif ext == ".pdf":
        facts, evidence = extract_pdf(path, document_id=document_id, kind=kind, id_gen=id_gen)
    elif ext in {".xlsx", ".xlsm"}:
        facts, evidence = extract_xlsx(path, document_id=document_id, kind=kind, id_gen=id_gen)
    elif ext == ".csv":
        facts, evidence = extract_csv(path, document_id=document_id, kind=kind, id_gen=id_gen)
    else:
        logger.warning("Unsupported file extension '%s' for %s", ext, path.name)
        ev = Evidence(
            id=id_gen.next_ev(),
            document_id=document_id,
            page=1,
            bbox=None,
            table_id=None,
            row=None,
            raw_text=f"UNSUPPORTED_FORMAT: {ext}",
            source="text",
            attrs={"unsupported_format": ext, "filename": path.name, "doc_kind": kind.value},
        )
        facts, evidence = [], [ev]

    for ev in evidence:
        ev.attrs.setdefault("doc_kind", kind.value)
    for ft in facts:
        ft.attrs.setdefault("doc_kind", kind.value)
    return facts, evidence
