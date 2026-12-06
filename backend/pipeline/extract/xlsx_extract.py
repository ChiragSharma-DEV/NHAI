from __future__ import annotations

import csv
import logging
from pathlib import Path
from typing import Any

from app.schemas import DocKind, Evidence, Fact
from pipeline.extract.ids import IdGenerator
from pipeline.extract.tables import TableRowRecord, extract_facts_from_table

logger = logging.getLogger(__name__)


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

    wb = openpyxl.load_workbook(path, read_only=False, data_only=True)
    try:
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            # Build lookup of merged cells -> (top_left_val, is_vertical_continuation)
            merged_lookup: dict[tuple[int, int], tuple[str, bool]] = {}
            for m_range in ws.merged_cells.ranges:
                tl_val = _format_cell(ws.cell(m_range.min_row, m_range.min_col).value)
                for r in range(m_range.min_row, m_range.max_row + 1):
                    for c in range(m_range.min_col, m_range.max_col + 1):
                        if r == m_range.min_row and c == m_range.min_col:
                            continue
                        is_vert = r > m_range.min_row
                        merged_lookup[(r, c)] = (tl_val, is_vert)

            max_col = ws.max_column or 0
            max_row = ws.max_row or 0
            if max_col == 0 or max_row == 0:
                continue

            table_rows: list[TableRowRecord] = []
            for r_1based in range(1, max_row + 1):
                cells: list[str] = []
                merged_flags: list[bool] = []
                for c_1based in range(1, max_col + 1):
                    if (r_1based, c_1based) in merged_lookup:
                        val_str, is_vert = merged_lookup[(r_1based, c_1based)]
                        cells.append(val_str)
                        merged_flags.append(is_vert)
                    else:
                        cells.append(_format_cell(ws.cell(r_1based, c_1based).value))
                        merged_flags.append(False)

                # Trim trailing empty cells uniformly after scanning, or keep full width
                if not any(c.strip() for c in cells):
                    continue

                row_0based = r_1based - 1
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
                    attrs={"sheet": sheet_name, "cells": cells, "doc_kind": kind.value},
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
