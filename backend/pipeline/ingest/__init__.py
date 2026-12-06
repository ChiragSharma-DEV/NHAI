from __future__ import annotations

import logging
import re
from pathlib import Path

from app.schemas import DocKind

logger = logging.getLogger(__name__)

_REF_NAME_RE = re.compile(
    r"(?:^|[\W_])(irc|morth|mord|bis|aashto|astm|manual|standard|specification|guideline|code)(?:$|[\W_\d])"
    r"|(?:^|[\W_])is[-_ ]?\d{2,5}(?:$|[\W_])",
    re.IGNORECASE,
)
_BOQ_NAME_RE = re.compile(
    r"(?:^|[\W_])(boq|bill[-_ ]?of[-_ ]?quantit\w*|abstract[-_ ]?of[-_ ]?cost|cost[-_ ]?estimate|rate[-_ ]?analysis)(?:$|[\W_])",
    re.IGNORECASE,
)
_SCHED_NAME_RE = re.compile(
    r"(?:^|[\W_])(schedule|sched|structure[-_ ]?list|bridge[-_ ]?inventory|culvert[-_ ]?list|inventory[-_ ]?of)(?:$|[\W_])",
    re.IGNORECASE,
)
_DRAWING_NAME_RE = re.compile(
    r"(?:^|[\W_])(drawing|drawings|drg|gad|alignment|plan[-_ ]?(?:and|&)[-_ ]?profile|cross[-_ ]?section|tcs|layout)(?:$|[\W_])",
    re.IGNORECASE,
)
_DPR_NAME_RE = re.compile(
    r"(?:^|[\W_])(dpr|detailed[-_ ]?project[-_ ]?report|main[-_ ]?report|chapter|executive[-_ ]?summary|feasibility|highway[-_ ]?design|pavement|traffic|hydrology)(?:$|[\W_])",
    re.IGNORECASE,
)


def _classify_by_text(text: str) -> DocKind | None:
    upper = text.upper()
    scores: dict[DocKind, int] = {
        DocKind.reference: 0,
        DocKind.boq: 0,
        DocKind.schedule: 0,
        DocKind.drawing: 0,
        DocKind.dpr_report: 0,
    }

    if re.search(r"\bIRC\s*[:\-]?\s*(?:SP\s*[:\-]?\s*)?\d+", upper):
        scores[DocKind.reference] += 5
    if "INDIAN ROADS CONGRESS" in upper or "MINISTRY OF ROAD TRANSPORT" in upper or "MORTH" in upper:
        scores[DocKind.reference] += 4
    if "STANDARD SPECIFICATIONS" in upper or "MANUAL OF SPECIFICATIONS" in upper or "CODE OF PRACTICE" in upper:
        scores[DocKind.reference] += 3

    if "BILL OF QUANTITIES" in upper or "SCHEDULE OF QUANTITIES" in upper or "BOQ" in upper:
        scores[DocKind.boq] += 5
    if all(tok in upper for tok in ("DESCRIPTION", "UNIT", "RATE", "AMOUNT")):
        scores[DocKind.boq] += 4
    if "ABSTRACT OF COST" in upper or "GRAND TOTAL" in upper:
        scores[DocKind.boq] += 3

    if re.search(r"SCHEDULE\s+OF\s+(?:STRUCTURES|BRIDGES|CULVERTS|MAJOR|MINOR)", upper):
        scores[DocKind.schedule] += 5
    if "TECHNICAL SCHEDULE" in upper or "STRUCTURE ID" in upper or "SPAN ARRANGEMENT" in upper:
        scores[DocKind.schedule] += 4
    if ("CULVERT" in upper or "BRIDGE" in upper or "VUP" in upper) and "CHAINAGE" in upper and "SPAN" in upper:
        scores[DocKind.schedule] += 3

    if "GENERAL ARRANGEMENT DRAWING" in upper or "DRAWING NO" in upper or "SCALE 1:" in upper:
        scores[DocKind.drawing] += 5
    if "TITLE BLOCK" in upper or "TYPICAL CROSS SECTION" in upper:
        scores[DocKind.drawing] += 3

    if "DETAILED PROJECT REPORT" in upper or "EXECUTIVE SUMMARY" in upper or "SALIENT FEATURES" in upper:
        scores[DocKind.dpr_report] += 4
    if re.search(r"\bCHAPTER\s*[-–:]?\s*(?:\d+|[IVX]+)\b", upper):
        scores[DocKind.dpr_report] += 3
    if "PROJECT HIGHWAY" in upper or "EXISTING ROAD" in upper or "PROPOSED ALIGNMENT" in upper:
        scores[DocKind.dpr_report] += 2

    best_kind, best_score = max(scores.items(), key=lambda kv: kv[1])
    return best_kind if best_score >= 3 else None


def _classify_xlsx(path: Path) -> DocKind:
    stem = path.stem
    if _BOQ_NAME_RE.search(stem):
        return DocKind.boq
    if _SCHED_NAME_RE.search(stem):
        return DocKind.schedule

    try:
        import openpyxl

        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            chunks: list[str] = list(wb.sheetnames)
            for name in wb.sheetnames[:3]:
                ws = wb[name]
                for idx, row in enumerate(ws.iter_rows(values_only=True)):
                    if idx >= 20:
                        break
                    row_txt = " ".join(str(c) for c in row if c is not None)
                    if row_txt.strip():
                        chunks.append(row_txt)
            combined = " ".join(chunks)
            by_text = _classify_by_text(combined)
            if by_text is not None:
                return by_text
        finally:
            wb.close()
    except Exception as exc:
        logger.warning("Failed to inspect xlsx %s during classify: %s", path, exc)

    return DocKind.boq if "boq" in stem.lower() else DocKind.other


def classify(path: Path) -> DocKind:
    """Classify a DPR pack file into a DocKind."""
    path = Path(path)
    ext = path.suffix.lower()
    stem = path.stem

    if ext in {".dxf", ".dwg"}:
        return DocKind.drawing

    if ext in {".xlsx", ".xlsm", ".xls", ".csv"}:
        return _classify_xlsx(path)

    # Strong filename matches first (reference before schedule so IRC manuals with 'Schedule' stay reference)
    if _REF_NAME_RE.search(stem):
        return DocKind.reference
    if _BOQ_NAME_RE.search(stem):
        return DocKind.boq
    if _SCHED_NAME_RE.search(stem):
        return DocKind.schedule
    if _DRAWING_NAME_RE.search(stem):
        return DocKind.drawing
    if _DPR_NAME_RE.search(stem):
        return DocKind.dpr_report

    if ext == ".pdf":
        try:
            import pymupdf as fitz

            with fitz.open(path) as doc:
                texts: list[str] = []
                total_drawings = 0
                is_landscape_large = False
                for i in range(min(3, len(doc))):
                    page = doc[i]
                    texts.append(page.get_text("text") or "")
                    rect = page.rect
                    if rect.width > rect.height and rect.width > 900:
                        is_landscape_large = True
                    try:
                        total_drawings += len(page.get_drawings())
                    except Exception as exc:
                        logger.debug("Skipping drawing vector count on page %d of %s: %s", i + 1, path.name, exc)
                combined = "\n".join(texts)
                by_text = _classify_by_text(combined)
                if by_text is not None:
                    return by_text
                if len(combined.strip()) < 40 and (is_landscape_large or total_drawings > 30):
                    return DocKind.drawing
                if len(combined.strip()) > 100:
                    return DocKind.dpr_report
        except Exception as exc:
            logger.warning("Failed to inspect PDF %s during classify: %s", path, exc)

    if ext in {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}:
        return DocKind.drawing

    return DocKind.other
