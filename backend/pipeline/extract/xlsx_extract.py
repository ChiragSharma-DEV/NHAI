from __future__ import annotations

import csv
import logging
import re
import zipfile
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from app.schemas import DocKind, Evidence, Fact
from pipeline.extract.ids import IdGenerator
from pipeline.extract.tables import TableRowRecord, extract_facts_from_table

logger = logging.getLogger(__name__)

_MAX_TRAILING_EMPTY_ROWS = 200
_MERGE_REF_RE = re.compile(rb'ref="([^"]+)"')
_ROW_R_RE = re.compile(rb'<row\b[^>]*\br="(\d+)"')
_NON_EMPTY_CELL_VAL_RE = re.compile(rb"<(?:v|t)\b[^>]*>\s*[^<\s]")


def _read_sheet_xml_meta(
    path: Path,
) -> tuple[dict[str, str], dict[str, list[tuple[int, int, int, int]]]]:
    """Read sheet XML zip paths and <mergeCells> coordinates without full DOM load."""
    from openpyxl.utils.cell import range_boundaries

    sheet_targets: dict[str, str] = {}
    merged_by_sheet: dict[str, list[tuple[int, int, int, int]]] = {}
    try:
        with zipfile.ZipFile(path) as zf:
            names = set(zf.namelist())
            if "xl/workbook.xml" not in names or "xl/_rels/workbook.xml.rels" not in names:
                return sheet_targets, merged_by_sheet
            wb_xml = ElementTree.fromstring(zf.read("xl/workbook.xml"))
            rels_xml = ElementTree.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
            rel_map = {
                r.attrib["Id"]: r.attrib["Target"]
                for r in rels_xml
                if "Id" in r.attrib and "Target" in r.attrib
            }
            for elem in wb_xml.iter():
                if not (elem.tag == "sheet" or elem.tag.endswith("}sheet")):
                    continue
                sheet_name = elem.attrib.get("name")
                rid = next(
                    (v for k, v in elem.attrib.items() if k == "r:id" or k.endswith("}id")),
                    None,
                )
                if not sheet_name or not rid or rid not in rel_map:
                    continue
                target = rel_map[rid].lstrip("/")
                if not target.startswith("xl/"):
                    target = f"xl/{target}"
                if target not in names:
                    continue
                sheet_targets[sheet_name] = target
                raw = zf.read(target)
                start = raw.find(b"<mergeCells")
                if start == -1:
                    continue
                end = raw.find(b"</mergeCells>", start)
                if end == -1:
                    continue
                ranges: list[tuple[int, int, int, int]] = []
                for ref_bytes in _MERGE_REF_RE.findall(raw[start:end]):
                    ranges.append(range_boundaries(ref_bytes.decode("ascii")))
                if ranges:
                    merged_by_sheet[sheet_name] = ranges
    except (zipfile.BadZipFile, ElementTree.ParseError, KeyError, ValueError) as exc:
        logger.debug("Skipping fast sheet XML scan for %s: %s", path.name, exc)
    return sheet_targets, merged_by_sheet


def _read_merged_ranges_by_sheet(path: Path) -> dict[str, list[tuple[int, int, int, int]]]:
    """Read <mergeCells> coordinates directly from OOXML zip without full DOM load."""
    _, merged_by_sheet = _read_sheet_xml_meta(path)
    return merged_by_sheet


def _find_non_empty_rows_after(
    path: Path,
    target: str | None,
    stopped_row: int,
) -> tuple[int, int] | None:
    """Return (first_row, last_row) of non-empty cells after stopped_row, or None."""
    if not target:
        return None
    try:
        with zipfile.ZipFile(path) as zf:
            raw = zf.read(target)
    except (zipfile.BadZipFile, KeyError):
        return None

    sd_start = raw.find(b"<sheetData")
    if sd_start == -1:
        return None
    sd_end = raw.find(b"</sheetData>", sd_start)
    sd = raw[sd_start:] if sd_end == -1 else raw[sd_start:sd_end]

    tail_start = -1
    for m in _ROW_R_RE.finditer(sd):
        if int(m.group(1)) > stopped_row:
            tail_start = m.start()
            break
    if tail_start == -1:
        return None

    tail = sd[tail_start:]
    first_val = _NON_EMPTY_CELL_VAL_RE.search(tail)
    if first_val is None:
        return None

    first_row_pos = tail.rfind(b"<row", 0, first_val.start())
    first_m = _ROW_R_RE.match(tail, first_row_pos) if first_row_pos != -1 else None
    first_row = int(first_m.group(1)) if first_m else stopped_row + 1

    last_val = first_val
    for last_val in _NON_EMPTY_CELL_VAL_RE.finditer(tail, first_val.end()):
        pass
    last_row_pos = tail.rfind(b"<row", 0, last_val.start())
    last_m = _ROW_R_RE.match(tail, last_row_pos) if last_row_pos != -1 else None
    last_row = int(last_m.group(1)) if last_m else first_row
    return first_row, max(first_row, last_row)


def _format_cell(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, float):
        if val.is_integer():
            return str(int(val))
        return f"{val:.6g}"
    return str(val).strip()


def extract_xlsx(
    path: Path,
    document_id: str,
    kind: DocKind,
    id_gen: IdGenerator,
) -> tuple[list[Fact], list[Evidence]]:
    """Extract Evidence and Facts from an XLSX/XLSM workbook."""
    import openpyxl

    facts: list[Fact] = []
    evidence: list[Evidence] = []

    sheet_targets, merged_by_sheet = _read_sheet_xml_meta(path)
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            merged_ranges = merged_by_sheet.get(sheet_name, [])

            top_left_coords: set[tuple[int, int]] = set()
            merged_targets: dict[tuple[int, int], tuple[tuple[int, int], bool]] = {}
            merged_rows_max_col: dict[int, int] = {}
            max_merged_row = 0
            for min_col, min_row, max_col, max_row in merged_ranges:
                max_merged_row = max(max_merged_row, max_row)
                top_left_coords.add((min_row, min_col))
                for r in range(min_row, max_row + 1):
                    merged_rows_max_col[r] = max(merged_rows_max_col.get(r, 0), max_col)
                    for c in range(min_col, max_col + 1):
                        if r == min_row and c == min_col:
                            continue
                        merged_targets[(r, c)] = ((min_row, min_col), r > min_row)

            top_left_values: dict[tuple[int, int], str] = {}
            pending_rows: list[tuple[int, list[str], list[bool]]] = []
            max_used_col = 0
            empty_streak = 0
            last_non_empty_row = 0
            stopped_row = 0
            stopped_early = False

            for r_1based, row_vals in enumerate(ws.iter_rows(values_only=True), start=1):
                merge_col_end = merged_rows_max_col.get(r_1based, 0)
                row_width = max(len(row_vals), merge_col_end)
                if row_width == 0:
                    empty_streak += 1
                    if empty_streak >= _MAX_TRAILING_EMPTY_ROWS and r_1based > max_merged_row:
                        stopped_early = True
                        stopped_row = r_1based
                        break
                    continue

                cells: list[str] = []
                merged_flags: list[bool] = []
                last_non_empty_idx = -1
                for c_1based in range(1, row_width + 1):
                    raw_val = row_vals[c_1based - 1] if c_1based <= len(row_vals) else None
                    if (r_1based, c_1based) in top_left_coords:
                        val_str = _format_cell(raw_val)
                        top_left_values[(r_1based, c_1based)] = val_str
                        is_vert = False
                    elif (r_1based, c_1based) in merged_targets:
                        tl_coord, is_vert = merged_targets[(r_1based, c_1based)]
                        val_str = top_left_values.get(tl_coord, "")
                    else:
                        val_str = _format_cell(raw_val)
                        is_vert = False
                    cells.append(val_str)
                    merged_flags.append(is_vert)
                    if val_str:
                        last_non_empty_idx = c_1based - 1

                if last_non_empty_idx < 0:
                    empty_streak += 1
                    if empty_streak >= _MAX_TRAILING_EMPTY_ROWS and r_1based > max_merged_row:
                        stopped_early = True
                        stopped_row = r_1based
                        break
                    continue

                empty_streak = 0
                last_non_empty_row = r_1based
                trimmed_cells = cells[: last_non_empty_idx + 1]
                trimmed_flags = merged_flags[: last_non_empty_idx + 1]
                max_used_col = max(max_used_col, len(trimmed_cells))
                pending_rows.append((r_1based - 1, trimmed_cells, trimmed_flags))

            skipped_range: tuple[int, int] | None = None
            if stopped_early:
                skipped_range = _find_non_empty_rows_after(
                    path,
                    sheet_targets.get(sheet_name),
                    stopped_row,
                )

            if pending_rows:
                table_rows: list[TableRowRecord] = []
                for row_0based, cells, merged_flags in pending_rows:
                    if len(cells) < max_used_col:
                        pad = max_used_col - len(cells)
                        cells = cells + [""] * pad
                        merged_flags = merged_flags + [False] * pad

                    raw_text = " | ".join(c for c in cells if c)
                    ev = Evidence(
                        id=id_gen.next_ev(),
                        document_id=document_id,
                        page=1,
                        bbox=None,
                        table_id=sheet_name,
                        row=row_0based,
                        raw_text=raw_text,
                        source="xlsx",
                        attrs={
                            "sheet": sheet_name,
                            "cells": cells,
                            "doc_kind": kind.value,
                            "last_non_empty_row": last_non_empty_row,
                        },
                    )
                    evidence.append(ev)
                    table_rows.append(
                        TableRowRecord(
                            row_idx=row_0based,
                            cells=cells,
                            evidence=ev,
                            merged_from_prev=merged_flags,
                        )
                    )

                t_facts, _ = extract_facts_from_table(
                    table_rows,
                    document_id=document_id,
                    kind=kind,
                    id_gen=id_gen,
                    table_id=sheet_name,
                )
                facts.extend(t_facts)

            if skipped_range is not None:
                first_skipped, last_skipped = skipped_range
                skip_start = stopped_row + 1
                logger.warning(
                    "Sheet '%s' in %s partially read: stopped after %d empty rows at row %d "
                    "(last non-empty row %d); skipped rows %d-%d (non-empty rows %d-%d).",
                    sheet_name,
                    path.name,
                    _MAX_TRAILING_EMPTY_ROWS,
                    stopped_row,
                    last_non_empty_row,
                    skip_start,
                    last_skipped,
                    first_skipped,
                    last_skipped,
                )
                partial_ev = Evidence(
                    id=id_gen.next_ev(),
                    document_id=document_id,
                    page=1,
                    bbox=None,
                    table_id=sheet_name,
                    row=last_non_empty_row,
                    raw_text=(
                        f"PARTIALLY_READ: sheet '{sheet_name}' stopped at row {stopped_row} "
                        f"(last non-empty row {last_non_empty_row}); skipped rows {skip_start}-{last_skipped}"
                    ),
                    source="xlsx",
                    attrs={
                        "sheet": sheet_name,
                        "doc_kind": kind.value,
                        "partial": True,
                        "partially_read": True,
                        "parse_failed": True,
                        "last_non_empty_row": last_non_empty_row,
                        "stopped_at_row": stopped_row,
                        "skipped_row_range": [skip_start, last_skipped],
                        "skipped_non_empty_range": [first_skipped, last_skipped],
                    },
                )
                evidence.append(partial_ev)
                facts.append(
                    Fact(
                        id=id_gen.next_ft(),
                        document_id=document_id,
                        kind="section",
                        key=f"sheet:{sheet_name}",
                        value=f"{sheet_name} (partially read)",
                        unit=None,
                        attrs={
                            "section_name": (
                                f"sheet:{sheet_name} (partially read: "
                                f"skipped rows {skip_start}-{last_skipped})"
                            ),
                            "sheet": sheet_name,
                            "doc_kind": kind.value,
                            "partial": True,
                            "partially_read": True,
                            "present": False,
                            "parse_failed": True,
                            "last_non_empty_row": last_non_empty_row,
                            "skipped_row_range": [skip_start, last_skipped],
                        },
                        evidence_ids=[partial_ev.id],
                    )
                )
    finally:
        wb.close()

    return facts, evidence


def extract_csv(
    path: Path,
    document_id: str,
    kind: DocKind,
    id_gen: IdGenerator,
) -> tuple[list[Fact], list[Evidence]]:
    """Extract Evidence and Facts from a CSV file."""
    facts: list[Fact] = []
    evidence: list[Evidence] = []
    table_rows: list[TableRowRecord] = []
    table_id = path.stem

    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f)
        for row_idx, row in enumerate(reader):
            cells = [c.strip() for c in row]
            if not any(cells):
                continue
            ev = Evidence(
                id=id_gen.next_ev(),
                document_id=document_id,
                page=1,
                bbox=None,
                table_id=table_id,
                row=row_idx,
                raw_text=" | ".join(c for c in cells if c),
                source="xlsx",
                attrs={"cells": cells, "format": "csv", "doc_kind": kind.value},
            )
            evidence.append(ev)
            table_rows.append(TableRowRecord(row_idx=row_idx, cells=cells, evidence=ev))

    t_facts, _ = extract_facts_from_table(
        table_rows,
        document_id=document_id,
        kind=kind,
        id_gen=id_gen,
        table_id=table_id,
    )
    facts.extend(t_facts)
    return facts, evidence
