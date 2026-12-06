from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeoutError
from pathlib import Path

from app.schemas import DocKind, Evidence, Fact
from pipeline.extract.cad_extract import extract_dwg, extract_dxf
from pipeline.extract.ids import IdGenerator
from pipeline.extract.pdf_extract import extract_pdf
from pipeline.extract.xlsx_extract import extract_csv, extract_xlsx

logger = logging.getLogger(__name__)

DOCUMENT_TIMEOUT_SECONDS = 900.0


def _build_parse_failed_result(
    path: Path,
    document_id: str,
    kind: DocKind,
    reason: str,
    *,
    timed_out: bool = False,
) -> tuple[list[Fact], list[Evidence]]:
    id_gen = IdGenerator(document_id)
    ev = Evidence(
        id=id_gen.next_ev(),
        document_id=document_id,
        page=1,
        bbox=None,
        table_id=None,
        row=None,
        raw_text=f"DOCUMENT_PARSE_FAILED: {reason}",
        source="text",
        attrs={
            "parse_failed": True,
            "reason": reason,
            "error": reason,
            "timed_out": timed_out,
            "filename": path.name,
            "doc_kind": kind.value,
        },
    )
    return [], [ev]


def _extract_document_sync(
    path: Path,
    document_id: str,
    kind: DocKind,
) -> tuple[list[Fact], list[Evidence]]:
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
        from app.core.config import OUT_OF_SCOPE_EXTENSIONS

        is_oos = ext in OUT_OF_SCOPE_EXTENSIONS
        logger.warning(
            "%s file extension '%s' for %s",
            "Out-of-scope" if is_oos else "Unsupported",
            ext,
            path.name,
        )
        ev = Evidence(
            id=id_gen.next_ev(),
            document_id=document_id,
            page=1,
            bbox=None,
            table_id=None,
            row=None,
            raw_text=f"OUT_OF_SCOPE: {path.name} ({ext})" if is_oos else f"UNSUPPORTED_FORMAT: {ext}",
            source="text",
            attrs={
                "out_of_scope": bool(is_oos),
                "unsupported_format": ext,
                "filename": path.name,
                "doc_kind": kind.value,
            },
        )
        facts, evidence = [], [ev]

    for ev in evidence:
        ev.attrs.setdefault("doc_kind", kind.value)
    for ft in facts:
        ft.attrs.setdefault("doc_kind", kind.value)
    return facts, evidence


def extract_document(
    path: Path,
    document_id: str,
    kind: DocKind,
    timeout_seconds: float = DOCUMENT_TIMEOUT_SECONDS,
) -> tuple[list[Fact], list[Evidence]]:
    """Extract structured Facts and grounded Evidence with a per-document timeout and error guard."""
    path = Path(path)
    pool = ThreadPoolExecutor(max_workers=1)
    future = pool.submit(_extract_document_sync, path, document_id, kind)
    try:
        facts, evidence = future.result(timeout=timeout_seconds)
    except FuturesTimeoutError:
        future.cancel()
        pool.shutdown(wait=False, cancel_futures=True)
        reason = f"Extraction timed out after {timeout_seconds:g}s"
        logger.error("Document %s (%s) parse_failed: %s", path.name, document_id, reason)
        return _build_parse_failed_result(path, document_id, kind, reason, timed_out=True)
    except Exception as exc:
        pool.shutdown(wait=False, cancel_futures=True)
        reason = str(exc) or exc.__class__.__name__
        logger.exception("Document %s (%s) parse_failed: %s", path.name, document_id, reason)
        return _build_parse_failed_result(path, document_id, kind, reason, timed_out=False)

    pool.shutdown(wait=True)
    return facts, evidence
