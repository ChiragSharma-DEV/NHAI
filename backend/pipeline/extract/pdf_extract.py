from __future__ import annotations

import logging
import re
import shutil
from pathlib import Path
from typing import Any

from app.schemas import DocKind, Evidence, Fact
from pipeline.extract.ids import IdGenerator
from pipeline.extract.patterns import (
    extract_chainage_ranges_from_text,
    extract_chainages_from_text,
    extract_chainages_with_offsets,
    extract_clause_citations_from_text,
    extract_clause_or_table_heading,
    extract_design_params,
    extract_dpr_section_heading,
    extract_reference_meta,
    extract_spans_and_dimensions_from_text,
    extract_structure_counts_from_text,
    extract_structure_ids,
    extract_structure_ids_with_offsets,
    format_chainage,
    is_title_block_text,
)
from pipeline.extract.tables import (
    TableRowRecord,
    _infer_structure_type,
    detect_table_schema,
    extract_facts_from_table,
)

logger = logging.getLogger(__name__)


def _clamp01(v: float) -> float:
    return round(max(0.0, min(1.0, v)), 4)


def _norm_bbox(
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    width: float,
    height: float,
    origin_x: float = 0.0,
    origin_y: float = 0.0,
) -> list[float]:
    w = width if width > 0 else 1.0
    h = height if height > 0 else 1.0
    nx0 = _clamp01((x0 - origin_x) / w)
    ny0 = _clamp01((y0 - origin_y) / h)
    nx1 = _clamp01((x1 - origin_x) / w)
    ny1 = _clamp01((y1 - origin_y) / h)
    if nx1 < nx0:
        nx0, nx1 = nx1, nx0
    if ny1 < ny0:
        ny0, ny1 = ny1, ny0
    return [nx0, ny0, nx1, ny1]


def _center_in_any_box(bbox: list[float], boxes: list[list[float]], tol: float = 0.005) -> bool:
    cx = (bbox[0] + bbox[2]) * 0.5
    cy = (bbox[1] + bbox[3]) * 0.5
    for bx0, by0, bx1, by1 in boxes:
        if (bx0 - tol) <= cx <= (bx1 + tol) and (by0 - tol) <= cy <= (by1 + tol):
            return True
    return False


def _clean_cell_text(val: str | None) -> str:
    if val is None:
        return ""
    return re.sub(r"\s+", " ", val.replace("\r", " ").replace("\n", " ")).strip()


def _try_ocr_page(fitz_page: Any, dpi: int = 200) -> tuple[str, list[dict[str, Any]]] | None:
    """
    Attempt OCR on a scanned page via pytesseract (if tesseract binary is available)
    or PaddleOCR (if installed). Returns (engine_name, lines) or None if unavailable.
    """
    tesseract_exe = shutil.which("tesseract") or shutil.which("tesseract.exe")
    if tesseract_exe:
        try:
            import pytesseract
            from PIL import Image

            pytesseract.pytesseract.tesseract_cmd = tesseract_exe
            pix = fitz_page.get_pixmap(dpi=dpi, alpha=False)
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
            grouped: dict[tuple[int, int, int], list[int]] = {}
            n = len(data.get("text", []))
            for i in range(n):
                txt = (data["text"][i] or "").strip()
                if not txt:
                    continue
                key = (
                    int(data["block_num"][i]),
                    int(data["par_num"][i]),
                    int(data["line_num"][i]),
                )
                grouped.setdefault(key, []).append(i)

            lines: list[dict[str, Any]] = []
            for key in sorted(grouped.keys()):
                idxs = grouped[key]
                words = [data["text"][i].strip() for i in idxs]
                confs = [float(data["conf"][i]) for i in idxs if float(data["conf"][i]) >= 0]
                x0 = min(int(data["left"][i]) for i in idxs)
                y0 = min(int(data["top"][i]) for i in idxs)
                x1 = max(int(data["left"][i]) + int(data["width"][i]) for i in idxs)
                y1 = max(int(data["top"][i]) + int(data["height"][i]) for i in idxs)
                mean_conf = round((sum(confs) / len(confs)) / 100.0, 4) if confs else 0.0
                lines.append(
                    {
                        "text": " ".join(words),
                        "bbox": _norm_bbox(x0, y0, x1, y1, pix.width, pix.height),
                        "confidence": mean_conf,
                    }
                )
            return "tesseract", lines
        except Exception as exc:
            logger.warning("Tesseract OCR failed on page %s: %s", fitz_page.number + 1, exc)

    # Optional PaddleOCR fallback if installed
    try:
        import numpy as np
        from paddleocr import PaddleOCR
        from PIL import Image

        pix = fitz_page.get_pixmap(dpi=dpi, alpha=False)
        img = np.array(Image.frombytes("RGB", [pix.width, pix.height], pix.samples))
        ocr = PaddleOCR(use_angle_cls=True, lang="en", show_log=False)
        res = ocr.ocr(img, cls=True)
        lines = []
        for block in res or []:
            for entry in block or []:
                pts, (txt, conf) = entry[0], entry[1]
                xs = [p[0] for p in pts]
                ys = [p[1] for p in pts]
                lines.append(
                    {
                        "text": str(txt).strip(),
                        "bbox": _norm_bbox(min(xs), min(ys), max(xs), max(ys), pix.width, pix.height),
                        "confidence": round(float(conf), 4),
                    }
                )
        return "paddleocr", lines
    except ImportError:
        return None
    except Exception as exc:
        logger.warning("PaddleOCR failed on page %s: %s", fitz_page.number + 1, exc)
        return None


def _resolve_sid_for_offset(
    start: int,
    end: int,
    sid_hits: list[tuple[str, int, int]],
    fallback_sid: str | None = None,
) -> str | None:
    """Choose the best matching structure_id for a span/chainage/dimension at [start, end]."""
    if not sid_hits:
        return fallback_sid
    if len(sid_hits) == 1:
        return sid_hits[0][0]
    preceding = [hit for hit in sid_hits if hit[2] <= start]
    if preceding:
        return max(preceding, key=lambda h: h[2])[0]
    return min(sid_hits, key=lambda h: abs(h[1] - end))[0]


def _emit_text_line_facts(
    text: str,
    ev: Evidence,
    document_id: str,
    kind: DocKind,
    id_gen: IdGenerator,
    ref_meta: dict[str, str],
    seen_clause_keys: set[str],
    seen_section_keys: set[str],
    corridor_end_m: int = 200_000,
    fallback_sid: str | None = None,
    context_text: str = "",
) -> list[Fact]:
    facts: list[Fact] = []
    sid_hits = (
        extract_structure_ids_with_offsets(text, require_context=True, context_text=context_text)
        if kind in (DocKind.dpr_report, DocKind.drawing, DocKind.schedule)
        else []
    )
    sids: list[str] = []
    for sid_val, _, _ in sid_hits:
        if sid_val not in sids:
            sids.append(sid_val)

    range_spans = [(m_lo, m_hi) for m_lo, m_hi, _ in extract_chainage_ranges_from_text(text)]
    ch_hits = extract_chainages_with_offsets(text)
    ch_by_sid: dict[str, int] = {}

    # 1. Chainages (linked to structure_id when a structure ID appears on the line or wrapping sentence)
    for ch_m, ch_raw, ch_start, ch_end in ch_hits:
        is_range_endpoint = any(ch_m in (r_lo, r_hi) for r_lo, r_hi in range_spans)
        linked_sid = None if is_range_endpoint else _resolve_sid_for_offset(ch_start, ch_end, sid_hits, fallback_sid)
        if linked_sid and linked_sid not in ch_by_sid:
            ch_by_sid[linked_sid] = ch_m
        ch_attrs: dict[str, Any] = {"raw": ch_raw, "source": ev.source, "doc_kind": kind.value}
        if linked_sid:
            ch_attrs["structure_id"] = linked_sid
        facts.append(
            Fact(
                id=id_gen.next_ft(),
                document_id=document_id,
                kind="chainage",
                key=format_chainage(ch_m),
                value=ch_m,
                unit="m",
                attrs=ch_attrs,
                evidence_ids=[ev.id],
            )
        )

    # 2. Design parameters
    for p_key, p_val, p_unit, p_raw in extract_design_params(text):
        facts.append(
            Fact(
                id=id_gen.next_ft(),
                document_id=document_id,
                kind="design_param",
                key=p_key,
                value=p_val,
                unit=p_unit,
                attrs={"raw": p_raw, "source": ev.source, "doc_kind": kind.value},
                evidence_ids=[ev.id],
            )
        )

    # 3. Reference clauses/tables in reference docs, OR standard citations in DPR prose/schedules/drawings
    if kind == DocKind.reference:
        parsed = extract_clause_or_table_heading(text)
        if parsed is not None:
            entry_type, c_key, heading = parsed
            dedup_id = f"{entry_type}:{c_key}"
            if dedup_id not in seen_clause_keys:
                seen_clause_keys.add(dedup_id)
                facts.append(
                    Fact(
                        id=id_gen.next_ft(),
                        document_id=document_id,
                        kind="clause_ref",
                        key=c_key,
                        value=heading,
                        unit=None,
                        attrs={
                            "code": ref_meta.get("code", ""),
                            "edition": ref_meta.get("edition", ""),
                            "clause": c_key,
                            "type": entry_type,
                            "doc_kind": kind.value,
                        },
                        evidence_ids=[ev.id],
                    )
                )
    else:
        for cite in extract_clause_citations_from_text(text):
            facts.append(
                Fact(
                    id=id_gen.next_ft(),
                    document_id=document_id,
                    kind="clause_ref",
                    key=cite["code"],
                    value=cite["edition"] or cite["clause"],
                    unit=None,
                    attrs={
                        "code": cite["code"],
                        "edition": cite["edition"],
                        "clause": cite["clause"],
                        "raw": cite["raw"],
                        "source": ev.source,
                        "doc_kind": kind.value,
                    },
                    evidence_ids=[ev.id],
                )
            )

    # 4. DPR chapter / section headings
    if kind in (DocKind.dpr_report, DocKind.schedule):
        sec = extract_dpr_section_heading(text)
        if sec is not None:
            sec_key, sec_title, level = sec
            dedup_sec = f"{sec_key}:{sec_title.lower()}"
            if dedup_sec not in seen_section_keys:
                seen_section_keys.add(dedup_sec)
                facts.append(
                    Fact(
                        id=id_gen.next_ft(),
                        document_id=document_id,
                        kind="section",
                        key=sec_key,
                        value=sec_title,
                        unit=None,
                        attrs={"level": level, "raw": text, "doc_kind": kind.value},
                        evidence_ids=[ev.id],
                    )
                )

    # 5. Spans, dimensions, and structure mentions in DPR text, schedules without tables, or drawings
    if kind in (DocKind.dpr_report, DocKind.drawing, DocKind.schedule):
        spans_found, dims_found = extract_spans_and_dimensions_from_text(text)
        span_by_sid: dict[str, dict[str, Any]] = {}
        dim_by_sid: dict[str, dict[str, Any]] = {}

        for span_parsed, sp_start, sp_end in spans_found:
            linked_sid = _resolve_sid_for_offset(sp_start, sp_end, sid_hits, fallback_sid)
            if linked_sid and linked_sid not in span_by_sid:
                span_by_sid[linked_sid] = span_parsed
            facts.append(
                Fact(
                    id=id_gen.next_ft(),
                    document_id=document_id,
                    kind="span",
                    key=linked_sid or "span",
                    value=span_parsed["total_span_m"],
                    unit="m",
                    attrs={
                        **span_parsed,
                        "source": ev.source,
                        "doc_kind": kind.value,
                        **({"structure_id": linked_sid} if linked_sid else {}),
                    },
                    evidence_ids=[ev.id],
                )
            )

        for dim_parsed, dm_start, dm_end in dims_found:
            linked_sid = _resolve_sid_for_offset(dm_start, dm_end, sid_hits, fallback_sid)
            if linked_sid and linked_sid not in dim_by_sid:
                dim_by_sid[linked_sid] = dim_parsed
            facts.append(
                Fact(
                    id=id_gen.next_ft(),
                    document_id=document_id,
                    kind="dimension",
                    key=linked_sid or "dimension",
                    value=dim_parsed.get("raw"),
                    unit=dim_parsed.get("unit"),
                    attrs={
                        **dim_parsed,
                        "dimension_name": "dimension",
                        "source": ev.source,
                        "doc_kind": kind.value,
                        **({"structure_id": linked_sid} if linked_sid else {}),
                    },
                    evidence_ids=[ev.id],
                )
            )

        for sid in sids:
            stype = _infer_structure_type(sid)
            facts.append(
                Fact(
                    id=id_gen.next_ft(),
                    document_id=document_id,
                    kind="structure",
                    key=sid,
                    value=stype or sid,
                    unit=None,
                    attrs={
                        "type": stype,
                        "structure_type": stype,
                        "structure_id": sid,
                        "span": span_by_sid.get(sid),
                        "dimensions": dim_by_sid.get(sid),
                        "chainage_m": ch_by_sid.get(sid),
                        "source": ev.source,
                        "context": text,
                        "doc_kind": kind.value,
                    },
                    evidence_ids=[ev.id],
                )
            )

    # 6. Narrative structure counts in DPR prose
    if kind == DocKind.dpr_report:
        counts_found = extract_structure_counts_from_text(text)
        if counts_found:
            ranges = extract_chainage_ranges_from_text(text)
            line_chs = extract_chainages_from_text(text)
            for c_item in counts_found:
                q_attrs: dict[str, Any] = {
                    "structure_type": c_item["structure_type"],
                    "raw": c_item["raw"],
                    "source": ev.source,
                    "doc_kind": kind.value,
                }
                if ranges:
                    q_attrs["chainage_start_m"] = ranges[0][0]
                    q_attrs["chainage_end_m"] = ranges[0][1]
                elif line_chs:
                    q_attrs["chainage_m"] = line_chs[0][0]
                    q_attrs["chainage"] = format_chainage(line_chs[0][0])
                else:
                    q_attrs["chainage_start_m"] = 0
                    q_attrs["chainage_end_m"] = corridor_end_m
                    q_attrs["inferred_corridor_range"] = True
                facts.append(
                    Fact(
                        id=id_gen.next_ft(),
                        document_id=document_id,
                        kind="quantity",
                        key=c_item["structure_type"],
                        value=float(c_item["count"]),
                        unit="nos",
                        attrs=q_attrs,
                        evidence_ids=[ev.id],
                    )
                )

    return facts


def extract_pdf(
    path: Path,
    document_id: str,
    kind: DocKind,
    id_gen: IdGenerator,
) -> tuple[list[Fact], list[Evidence]]:
    """Extract Evidence and Facts from a native or scanned PDF."""
    import pdfplumber
    import pymupdf

    facts: list[Fact] = []
    evidence: list[Evidence] = []

    num_pages = 0
    close_errors: list[str] = []
    fitz_doc = None
    plumber_doc = None
    try:
        fitz_doc = pymupdf.open(str(path))
        if kind != DocKind.drawing:
            plumber_doc = pdfplumber.open(str(path))
        # Read title pages (1-2) for reference code/edition metadata
        first_pages_text: list[str] = []
        for idx in range(min(2, len(fitz_doc))):
            try:
                first_pages_text.append(fitz_doc[idx].get_text("text") or "")
            except Exception:
                first_pages_text.append("")
        ref_meta = extract_reference_meta(first_pages_text, path.name) if kind == DocKind.reference else {}

        prev_col_map: dict[int, str] | None = None
        seen_clause_keys: set[str] = set()
        seen_section_keys: set[str] = set()

        num_pages = len(fitz_doc)
        for page_idx in range(num_pages):
            page_no = page_idx + 1
            try:
                fitz_page = fitz_doc[page_idx]
                p_page = plumber_doc.pages[page_idx] if plumber_doc is not None else None

                pw = float(fitz_page.rect.width) or 1.0
                ph = float(fitz_page.rect.height) or 1.0
                if p_page is not None:
                    p_origin_x = float(p_page.bbox[0])
                    p_origin_y = float(p_page.bbox[1])
                    p_width = float(p_page.width) or pw
                    p_height = float(p_page.height) or ph
                else:
                    p_origin_x = 0.0
                    p_origin_y = 0.0
                    p_width = pw
                    p_height = ph

                fitz_plain = (fitz_page.get_text("text") or "").strip()

                # Scanned page / no text layer check
                if len(fitz_plain) < 20:
                    ocr_res = _try_ocr_page(fitz_page)
                    if ocr_res is not None:
                        engine_name, ocr_lines = ocr_res
                        if ocr_lines:
                            for line in ocr_lines:
                                ev = Evidence(
                                    id=id_gen.next_ev(),
                                    document_id=document_id,
                                    page=page_no,
                                    bbox=line["bbox"],
                                    table_id=None,
                                    row=None,
                                    raw_text=line["text"],
                                    source="ocr",
                                    attrs={
                                        "confidence": line["confidence"],
                                        "engine": engine_name,
                                        "no_text_layer": True,
                                        "doc_kind": kind.value,
                                    },
                                )
                                evidence.append(ev)
                                facts.extend(
                                    _emit_text_line_facts(
                                        line["text"],
                                        ev,
                                        document_id,
                                        kind,
                                        id_gen,
                                        ref_meta,
                                        seen_clause_keys,
                                        seen_section_keys,
                                    )
                                )
                        else:
                            evidence.append(
                                Evidence(
                                    id=id_gen.next_ev(),
                                    document_id=document_id,
                                    page=page_no,
                                    bbox=[0.0, 0.0, 1.0, 1.0],
                                    table_id=None,
                                    row=None,
                                    raw_text="",
                                    source="ocr",
                                    attrs={
                                        "confidence": 0.0,
                                        "engine": engine_name,
                                        "no_text_layer": True,
                                        "empty_ocr": True,
                                        "doc_kind": kind.value,
                                    },
                                )
                            )
                    else:
                        evidence.append(
                            Evidence(
                                id=id_gen.next_ev(),
                                document_id=document_id,
                                page=page_no,
                                bbox=[0.0, 0.0, 1.0, 1.0],
                                table_id=None,
                                row=None,
                                raw_text="OCR_UNAVAILABLE",
                                source="ocr",
                                attrs={
                                    "confidence": 0.0,
                                    "ocr_unavailable": True,
                                    "unreadable_scan": True,
                                    "no_text_layer": True,
                                    "doc_kind": kind.value,
                                },
                            )
                        )
                    continue

                page_ev_start_idx = len(evidence)
                page_fact_start_idx = len(facts)

                pymupdf.TOOLS.mupdf_warnings(reset=True)
                text_dict = fitz_page.get_text("dict", sort=True)
                mupdf_warn = pymupdf.TOOLS.mupdf_warnings(reset=True).strip()
                malformed_text_blocks = sum(
                    1
                    for b in text_dict.get("blocks", [])
                    if b.get("type") == 0
                    and (
                        not b.get("lines")
                        or (
                            b.get("bbox")
                            and len(b["bbox"]) == 4
                            and (b["bbox"][0] > b["bbox"][2] or b["bbox"][1] > b["bbox"][3])
                        )
                    )
                )
                if not mupdf_warn and malformed_text_blocks == 0:
                    try:
                        _ = fitz_page.get_drawings()
                    except Exception as exc:
                        mupdf_warn = str(exc)
                    draw_warn = pymupdf.TOOLS.mupdf_warnings(reset=True).strip()
                    if draw_warn:
                        mupdf_warn = draw_warn

                # 1. Extract tables using pdfplumber (skip for drawings; extract text only)
                table_bboxes: list[list[float]] = []
                table_text_blobs: list[str] = []

                found_tables = (
                    (p_page.find_tables() or [])
                    if (kind != DocKind.drawing and p_page is not None)
                    else []
                )
                for t_idx, tbl in enumerate(found_tables):
                    table_id = f"p{page_no}-t{t_idx + 1}"
                    raw_grid = tbl.extract() or []
                    if not raw_grid:
                        continue

                    t_norm_bbox = _norm_bbox(
                        tbl.bbox[0],
                        tbl.bbox[1],
                        tbl.bbox[2],
                        tbl.bbox[3],
                        p_width,
                        p_height,
                        p_origin_x,
                        p_origin_y,
                    )
                    table_bboxes.append(t_norm_bbox)

                    tbl_rows_objs = getattr(tbl, "rows", [])
                    table_records: list[TableRowRecord] = []
                    prev_cells: list[str] = []
                    prev_boxes: list[tuple[float, float, float, float] | None] = []
                    all_table_strings: list[str] = []

                    num_rows = len(raw_grid)
                    for r_idx in range(num_rows):
                        raw_row = raw_grid[r_idx]
                        row_boxes: list[tuple[float, float, float, float] | None] = (
                            list(tbl_rows_objs[r_idx].cells) if r_idx < len(tbl_rows_objs) else []
                        )
                        next_boxes: list[tuple[float, float, float, float] | None] = (
                            list(tbl_rows_objs[r_idx + 1].cells)
                            if (r_idx + 1) < len(tbl_rows_objs)
                            else []
                        )

                        cleaned_cells: list[str] = []
                        merged_from_prev: list[bool] = []
                        merged_cols_indices: list[int] = []

                        for c_idx, raw_val in enumerate(raw_row):
                            c_box = row_boxes[c_idx] if c_idx < len(row_boxes) else None
                            p_box = prev_boxes[c_idx] if c_idx < len(prev_boxes) else None

                            is_vert_merge = (
                                r_idx > 0
                                and raw_val is None
                                and (c_box is None or (p_box is not None and c_box == p_box))
                            )
                            if is_vert_merge:
                                val_str = prev_cells[c_idx] if c_idx < len(prev_cells) else ""
                                cleaned_cells.append(val_str)
                                merged_from_prev.append(True)
                                merged_cols_indices.append(c_idx)
                            elif raw_val is None and r_idx <= 1 and c_idx > 0:
                                # Horizontal merge in header rows
                                l_box = row_boxes[c_idx - 1] if (c_idx - 1) < len(row_boxes) else None
                                if c_box is None or (l_box is not None and c_box == l_box):
                                    cleaned_cells.append(cleaned_cells[c_idx - 1])
                                    merged_from_prev.append(False)
                                else:
                                    cleaned_cells.append("")
                                    merged_from_prev.append(False)
                            else:
                                cleaned_cells.append(_clean_cell_text(raw_val))
                                merged_from_prev.append(False)

                        # Compute tight row bbox avoiding vertically-merged full-span boxes
                        unmerged_boxes = []
                        all_valid_boxes = [b for b in row_boxes if b is not None]
                        for c_idx, b in enumerate(row_boxes):
                            if b is None:
                                continue
                            p_box = prev_boxes[c_idx] if c_idx < len(prev_boxes) else None
                            n_box = next_boxes[c_idx] if c_idx < len(next_boxes) else None
                            if b != p_box and b != n_box:
                                unmerged_boxes.append(b)

                        if unmerged_boxes:
                            rx0 = min(b[0] for b in all_valid_boxes) if all_valid_boxes else tbl.bbox[0]
                            rx1 = max(b[2] for b in all_valid_boxes) if all_valid_boxes else tbl.bbox[2]
                            ry0 = min(b[1] for b in unmerged_boxes)
                            ry1 = max(b[3] for b in unmerged_boxes)
                            row_bbox = _norm_bbox(rx0, ry0, rx1, ry1, p_width, p_height, p_origin_x, p_origin_y)
                        elif all_valid_boxes:
                            # Fallback if all cells are merged
                            rx0 = min(b[0] for b in all_valid_boxes)
                            ry0 = min(b[1] for b in all_valid_boxes)
                            rx1 = max(b[2] for b in all_valid_boxes)
                            ry1 = max(b[3] for b in all_valid_boxes)
                            row_bbox = _norm_bbox(rx0, ry0, rx1, ry1, p_width, p_height, p_origin_x, p_origin_y)
                        else:
                            row_bbox = t_norm_bbox

                        raw_row_text = " | ".join(c for c in cleaned_cells if c)
                        all_table_strings.extend(c for c in cleaned_cells if c)

                        ev_attrs: dict[str, Any] = {"cells": cleaned_cells, "doc_kind": kind.value}
                        if merged_cols_indices:
                            ev_attrs["merged_from_prev_cols"] = merged_cols_indices

                        ev = Evidence(
                            id=id_gen.next_ev(),
                            document_id=document_id,
                            page=page_no,
                            bbox=row_bbox,
                            table_id=table_id,
                            row=r_idx,
                            raw_text=raw_row_text,
                            source="table",
                            attrs=ev_attrs,
                        )
                        evidence.append(ev)
                        table_records.append(
                            TableRowRecord(
                                row_idx=r_idx,
                                cells=cleaned_cells,
                                evidence=ev,
                                merged_from_prev=merged_from_prev,
                            )
                        )
                        prev_cells = cleaned_cells
                        prev_boxes = row_boxes

                    table_text_blobs.append(" ".join(all_table_strings).lower())
                    t_facts, prev_col_map = extract_facts_from_table(
                        table_records,
                        document_id=document_id,
                        kind=kind,
                        id_gen=id_gen,
                        table_id=table_id,
                        prev_col_map=prev_col_map,
                    )
                    facts.extend(t_facts)

                # 2. Extract non-table text lines using PyMuPDF (reuse text_dict from above)
                combined_table_text = " ".join(table_text_blobs)
                page_text_blocks: list[list[tuple[str, Evidence]]] = []
                flat_text_lines: list[tuple[str, Evidence]] = []

                for block in text_dict.get("blocks", []):
                    if block.get("type") != 0:
                        continue
                    block_line_evs: list[tuple[str, Evidence]] = []
                    for line in block.get("lines", []):
                        spans = line.get("spans", [])
                        if not spans:
                            continue
                        raw_line = "".join(s.get("text", "") for s in spans)
                        line_text = re.sub(r"\s+", " ", raw_line).strip()
                        if not line_text:
                            continue

                        lb = line.get("bbox")
                        if not lb or len(lb) != 4:
                            continue
                        norm_lb = _norm_bbox(lb[0], lb[1], lb[2], lb[3], pw, ph)

                        # Avoid duplicating text already captured in pdfplumber tables
                        if (
                            table_bboxes
                            and _center_in_any_box(norm_lb, table_bboxes)
                            and line_text.lower() in combined_table_text
                        ):
                            continue

                        max_size = round(max(float(s.get("size", 0.0)) for s in spans), 2)
                        is_bold = any(
                            "bold" in str(s.get("font", "")).lower() or (int(s.get("flags", 0)) & 16)
                            for s in spans
                        )

                        ev = Evidence(
                            id=id_gen.next_ev(),
                            document_id=document_id,
                            page=page_no,
                            bbox=norm_lb,
                            table_id=None,
                            row=None,
                            raw_text=line_text,
                            source="text",
                            attrs={"font_size": max_size, "bold": is_bold, "doc_kind": kind.value},
                        )
                        evidence.append(ev)
                        block_line_evs.append((line_text, ev))
                        flat_text_lines.append((line_text, ev))
                    if block_line_evs:
                        page_text_blocks.append(block_line_evs)

                # Detect pipe-delimited borderless tables on the page (skip for drawings; extract text only)
                pipe_table_indices: set[int] = set()
                text_table_counter = 0
                idx_cursor = 0 if kind != DocKind.drawing else len(flat_text_lines)
                while idx_cursor < len(flat_text_lines):
                    if "|" in flat_text_lines[idx_cursor][0]:
                        run_end = idx_cursor + 1
                        while run_end < len(flat_text_lines) and "|" in flat_text_lines[run_end][0]:
                            run_end += 1
                        if run_end - idx_cursor >= 2:
                            cand_records: list[TableRowRecord] = []
                            for r_off, (l_txt, l_ev) in enumerate(flat_text_lines[idx_cursor:run_end]):
                                cells = [c.strip() for c in l_txt.split("|")]
                                cand_records.append(TableRowRecord(row_idx=r_off, cells=cells, evidence=l_ev))
                            _, cand_cols, _ = detect_table_schema(cand_records, prev_col_map=prev_col_map)
                            if len(cand_cols) >= 2:
                                text_table_counter += 1
                                txt_tbl_id = f"p{page_no}-text-t{text_table_counter}"
                                for r_off, rec in enumerate(cand_records):
                                    rec.evidence.table_id = txt_tbl_id
                                    rec.evidence.row = r_off
                                    rec.evidence.attrs["cells"] = rec.cells
                                t_facts, prev_col_map = extract_facts_from_table(
                                    cand_records,
                                    document_id=document_id,
                                    kind=kind,
                                    id_gen=id_gen,
                                    table_id=txt_tbl_id,
                                    prev_col_map=prev_col_map,
                                )
                                facts.extend(t_facts)
                                pipe_table_indices.update(range(idx_cursor, run_end))
                        idx_cursor = run_end
                    else:
                        idx_cursor += 1

                pipe_ev_ids = {flat_text_lines[i][1].id for i in pipe_table_indices}

                # Build horizontal row context per text line (so 'VUP-01' beside 'KM 12+450' has context)
                line_ymid: dict[str, float] = {}
                for l_txt, l_ev in flat_text_lines:
                    if l_ev.id not in pipe_ev_ids and l_ev.bbox and not is_title_block_text(l_txt):
                        line_ymid[l_ev.id] = (l_ev.bbox[1] + l_ev.bbox[3]) * 0.5

                neighbor_ctx_by_id: dict[str, str] = {}
                for l_txt, l_ev in flat_text_lines:
                    ym = line_ymid.get(l_ev.id)
                    if ym is None:
                        continue
                    peers = [
                        o_txt
                        for o_txt, o_ev in flat_text_lines
                        if o_ev.id != l_ev.id
                        and o_ev.id in line_ymid
                        and abs(line_ymid[o_ev.id] - ym) <= 0.015
                    ]
                    if peers:
                        neighbor_ctx_by_id[l_ev.id] = " ".join(peers)

                for block_line_evs in page_text_blocks:
                    prev_block_sid: str | None = None
                    for line_text, ev in block_line_evs:
                        if ev.id in pipe_ev_ids:
                            prev_block_sid = None
                            continue
                        row_ctx = neighbor_ctx_by_id.get(ev.id, "")
                        line_sids = (
                            extract_structure_ids(line_text, require_context=True, context_text=row_ctx)
                            if kind in (DocKind.dpr_report, DocKind.drawing, DocKind.schedule)
                            else []
                        )
                        is_sec = bool(extract_dpr_section_heading(line_text)) if kind in (DocKind.dpr_report, DocKind.schedule) else False
                        fallback_sid = None if (line_sids or is_sec) else prev_block_sid
                        facts.extend(
                            _emit_text_line_facts(
                                line_text,
                                ev,
                                document_id,
                                kind,
                                id_gen,
                                ref_meta,
                                seen_clause_keys,
                                seen_section_keys,
                                fallback_sid=fallback_sid,
                                context_text=row_ctx,
                            )
                        )
                        if line_text.rstrip().endswith((".", ";", "!", "?")):
                            prev_block_sid = None
                        elif line_sids:
                            prev_block_sid = line_sids[-1]
                        elif is_sec:
                            prev_block_sid = None

                for block_line_evs in page_text_blocks:
                    # Handle wrapped chainage or design_param split across consecutive lines in a block
                    for idx_l in range(len(block_line_evs) - 1):
                        prev_txt, prev_ev = block_line_evs[idx_l]
                        next_txt, next_ev = block_line_evs[idx_l + 1]
                        if prev_ev.id in pipe_ev_ids or next_ev.id in pipe_ev_ids:
                            continue
                        tail_m = re.search(
                            r"((?:ch(?:ainage)?\.?|km\.?)\s*[:\-]?|\b\d{1,4}\s*\+)$",
                            prev_txt,
                            re.IGNORECASE,
                        )
                        if tail_m:
                            head_m = re.match(r"^(\d{1,4}(?:\s*\+\s*\d{1,3}|\.\d+)?(?:\s*(?:m|km))?)\b", next_txt, re.IGNORECASE)
                            if head_m:
                                seam = f"{tail_m.group(1)} {head_m.group(1)}"
                                prev_ctx = neighbor_ctx_by_id.get(prev_ev.id, "")
                                prev_sids = (
                                    extract_structure_ids(prev_txt, require_context=True, context_text=prev_ctx)
                                    if kind in (DocKind.dpr_report, DocKind.drawing, DocKind.schedule)
                                    else []
                                )
                                for ch_m, ch_raw in extract_chainages_from_text(seam):
                                    w_attrs: dict[str, Any] = {
                                        "raw": ch_raw,
                                        "source": "text",
                                        "wrapped": True,
                                        "doc_kind": kind.value,
                                    }
                                    if prev_sids:
                                        w_attrs["structure_id"] = prev_sids[-1]
                                    facts.append(
                                        Fact(
                                            id=id_gen.next_ft(),
                                            document_id=document_id,
                                            kind="chainage",
                                            key=format_chainage(ch_m),
                                            value=ch_m,
                                            unit="m",
                                            attrs=w_attrs,
                                            evidence_ids=[prev_ev.id, next_ev.id],
                                        )
                                    )
                        param_tail = re.search(
                            r"((?:design\s+speed|carriageway\s+width|right\s+of\s+way|design\s+cbr|design\s+life|design\s+traffic)\s*[:=\-]?)$",
                            prev_txt,
                            re.IGNORECASE,
                        )
                        if param_tail:
                            head_p = re.match(r"^(\d+(?:\.\d+)?\s*(?:kmph|km/h|kph|m|mtr|metres?|meters?|%|years?|yrs?|msa)\b)", next_txt, re.IGNORECASE)
                            if head_p:
                                seam = f"{param_tail.group(1)} {head_p.group(1)}"
                                for p_key, p_val, p_unit, p_raw in extract_design_params(seam):
                                    facts.append(
                                        Fact(
                                            id=id_gen.next_ft(),
                                            document_id=document_id,
                                            kind="design_param",
                                            key=p_key,
                                            value=p_val,
                                            unit=p_unit,
                                            attrs={"raw": p_raw, "source": "text", "wrapped": True, "doc_kind": kind.value},
                                            evidence_ids=[prev_ev.id, next_ev.id],
                                        )
                                    )

                if malformed_text_blocks > 0 or mupdf_warn:
                    malformed_reasons: list[str] = []
                    if malformed_text_blocks > 0:
                        malformed_reasons.append(f"{malformed_text_blocks} malformed/empty text blocks")
                    if mupdf_warn:
                        malformed_reasons.append(mupdf_warn.splitlines()[0])
                    reason_str = "; ".join(malformed_reasons)
                    logger.warning("Page %d of %s has malformed PDF objects: %s", page_no, path.name, reason_str)
                    page_referenced_eids = {
                        eid
                        for ft in facts[page_fact_start_idx:]
                        for eid in ft.evidence_ids
                    }
                    for page_ev in evidence[page_ev_start_idx:]:
                        page_ev.attrs["malformed_pdf"] = True
                        page_ev.attrs["parse_failed_reason"] = reason_str
                        if page_ev.id in page_referenced_eids:
                            page_ev.attrs["parse_failed"] = True
                        if malformed_text_blocks > 0:
                            page_ev.attrs["malformed_text_blocks"] = malformed_text_blocks
                        if mupdf_warn:
                            page_ev.attrs["mupdf_warning"] = mupdf_warn.splitlines()[0]
                    if not page_referenced_eids:
                        evidence.append(
                            Evidence(
                                id=id_gen.next_ev(),
                                document_id=document_id,
                                page=page_no,
                                bbox=[0.0, 0.0, 1.0, 1.0],
                                table_id=None,
                                row=None,
                                raw_text=f"MALFORMED_PDF_PAGE: {reason_str}",
                                source="text",
                                attrs={
                                    "parse_failed": True,
                                    "malformed_pdf": True,
                                    "parse_failed_reason": reason_str,
                                    **({"malformed_text_blocks": malformed_text_blocks} if malformed_text_blocks > 0 else {}),
                                    **({"mupdf_warning": mupdf_warn.splitlines()[0]} if mupdf_warn else {}),
                                    "doc_kind": kind.value,
                                },
                            )
                        )

            except Exception as exc:
                logger.warning("Failed to parse page %d of %s: %s", page_no, path.name, exc)
                evidence.append(
                    Evidence(
                        id=id_gen.next_ev(),
                        document_id=document_id,
                        page=page_no,
                        bbox=[0.0, 0.0, 1.0, 1.0],
                        table_id=None,
                        row=None,
                        raw_text="PAGE_PARSE_FAILED",
                        source="text",
                        attrs={"parse_failed": True, "error": str(exc), "doc_kind": kind.value},
                    )
                )

        # Reference PDFs without numbered clauses/tables still cite their standard code/edition on pages 1-2
        if kind == DocKind.reference and ref_meta.get("code") and not any(f.kind == "clause_ref" for f in facts):
            anchor_ev = next(
                (
                    e
                    for e in evidence
                    if e.page <= 2
                    and not e.attrs.get("ocr_unavailable")
                    and not e.attrs.get("parse_failed")
                    and not e.attrs.get("empty_ocr")
                    and e.raw_text.strip()
                ),
                None,
            )
            if anchor_ev is not None:
                facts.append(
                    Fact(
                        id=id_gen.next_ft(),
                        document_id=document_id,
                        kind="clause_ref",
                        key=ref_meta["code"],
                        value=ref_meta.get("edition") or ref_meta["code"],
                        unit=None,
                        attrs={
                            "code": ref_meta["code"],
                            "edition": ref_meta.get("edition", ""),
                            "clause": "General",
                            "type": "standard",
                            "doc_kind": kind.value,
                        },
                        evidence_ids=[anchor_ev.id],
                    )
                )
    finally:
        if fitz_doc is not None:
            try:
                fitz_doc.close()
            except Exception as exc:
                msg = f"Failed to close PyMuPDF document {path.name}: {exc}"
                logger.warning("%s", msg)
                close_errors.append(msg)
        if plumber_doc is not None:
            try:
                try:
                    plumber_doc.close()
                except Exception as exc:
                    msg = f"Failed to close pdfplumber document {path.name}: {exc}"
                    logger.warning("%s", msg)
                    close_errors.append(msg)
            finally:
                plumber_doc = None

        if close_errors:
            warning_msg = "; ".join(close_errors)
            partial_ev = Evidence(
                id=id_gen.next_ev(),
                document_id=document_id,
                page=max(1, num_pages),
                bbox=None,
                table_id=None,
                row=None,
                raw_text=f"PARTIALLY_READ: {warning_msg}",
                source="text",
                attrs={
                    "doc_kind": kind.value,
                    "warning": warning_msg,
                    "warnings": list(close_errors),
                    "partial": True,
                    "partially_read": True,
                    "parse_failed": True,
                    "close_error": warning_msg,
                },
            )
            evidence.append(partial_ev)
            facts.append(
                Fact(
                    id=id_gen.next_ft(),
                    document_id=document_id,
                    kind="section",
                    key=f"doc:{path.name}",
                    value=f"{path.name} (partially read)",
                    unit=None,
                    attrs={
                        "section_name": f"doc:{path.name} (partially read: {warning_msg})",
                        "doc_kind": kind.value,
                        "warning": warning_msg,
                        "warnings": list(close_errors),
                        "partial": True,
                        "partially_read": True,
                        "present": False,
                        "parse_failed": True,
                        "close_error": warning_msg,
                    },
                    evidence_ids=[partial_ev.id],
                )
            )

    return facts, evidence
