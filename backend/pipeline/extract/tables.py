from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.schemas import DocKind, Evidence, Fact
from pipeline.extract.ids import IdGenerator
from pipeline.extract.patterns import (
    extract_chainages_from_text,
    extract_structure_ids,
    format_chainage,
    parse_dimensions,
    parse_span,
)
from pipeline.normalize import normalize_unit, parse_chainage, parse_indian_number

_TOTAL_RE = re.compile(
    r"\b(grand\s+total|sub[\s\-]?total|total\s+amount|total\s+cost|total\s+estimated|net\s+total|carried\s+over|total)\b",
    re.IGNORECASE,
)

_HEADER_KEYWORDS: list[tuple[str, re.Pattern[str]]] = [
    ("serial", re.compile(r"^(?:s\.?\s*no\.?|sr\.?\s*no\.?|sl\.?\s*no\.?|serial\s*(?:no\.?|number|#)?)$", re.IGNORECASE)),
    ("item_code", re.compile(r"^(?:item\s*(?:no\.?|code|#)|boq\s*(?:item\s*)?(?:no\.?|code)|code)$", re.IGNORECASE)),
    ("structure_id", re.compile(r"(?:structure\s*(?:id|no\.?|number)|str\.?\s*id|bridge\s*(?:no\.?|id)|culvert\s*(?:no\.?|id))", re.IGNORECASE)),
    ("structure_type", re.compile(r"(?:type\s*of\s*structure|structure\s*type|type\s*of\s*bridge|type\s*of\s*culvert|^type$|category)", re.IGNORECASE)),
    ("description", re.compile(r"(?:description|particulars|item\s*of\s*work|work\s*description|name\s*of\s*structure)", re.IGNORECASE)),
    ("chainage", re.compile(r"(?:chainage|design\s*ch|existing\s*ch|^ch\.?$|location)", re.IGNORECASE)),
    ("span", re.compile(r"(?:span\s*arrangement|^spans?$|no\.?\s*(?:&|and)\s*span|span\s*\(?m\)?)", re.IGNORECASE)),
    ("width", re.compile(r"(?:^width\b|carriageway\s*width|clear\s*width|vent\s*width)", re.IGNORECASE)),
    ("height", re.compile(r"(?:^height\b|clear\s*height|vent\s*height|vertical\s*clearance)", re.IGNORECASE)),
    ("dimensions", re.compile(r"(?:dimensions?|size|opening|barrel\s*size|box\s*size|dia(?:meter)?)", re.IGNORECASE)),
    ("quantity", re.compile(r"(?:^qty\.?$|quantity|quantities|approx\.?\s*qty)", re.IGNORECASE)),
    ("unit", re.compile(r"(?:^units?$|^uom$)", re.IGNORECASE)),
    ("rate", re.compile(r"(?:^rate\b|unit\s*rate|rate\s*\(?rs\.?\)?|rate\s*in\s*rs)", re.IGNORECASE)),
    ("amount", re.compile(r"(?:^amount\b|total\s*amount|total\s*cost|amount\s*\(?rs\.?\)?|cost\s*\(?rs\.?\)?)", re.IGNORECASE)),
]


@dataclass
class TableRowRecord:
    row_idx: int
    cells: list[str]
    evidence: Evidence
    merged_from_prev: list[bool] = field(default_factory=list)


def _match_header_role(cell: str) -> str | None:
    cleaned = re.sub(r"\s+", " ", cell.strip())
    if not cleaned or len(cleaned) > 60:
        return None
    for role, pattern in _HEADER_KEYWORDS:
        if pattern.search(cleaned):
            return role
    return None


def detect_table_schema(
    rows: list[TableRowRecord],
    prev_col_map: dict[int, str] | None = None,
) -> tuple[int, dict[int, str], list[str]]:
    """
    Detect header row index, column role mapping, and normalized header names.
    Returns (data_start_idx, col_map, header_labels).
    """
    if not rows:
        return 0, {}, []

    best_idx = -1
    best_score = 0
    best_roles: dict[int, str] = {}

    for i in range(min(5, len(rows))):
        roles: dict[int, str] = {}
        for c_idx, cell in enumerate(rows[i].cells):
            role = _match_header_role(cell)
            if role and role not in roles.values() or role in ("width", "height") and role not in roles.values():
                roles[c_idx] = role
        score = len(roles)
        # Prefer rows that do not look like pure numeric data
        if score > best_score:
            best_score = score
            best_idx = i
            best_roles = roles

    if best_idx >= 0 and best_score >= 2:
        headers = [c.strip() for c in rows[best_idx].cells]
        data_start = best_idx + 1
        # Check for a sub-header row immediately following (e.g. merged "Dimensions" -> "Width", "Height")
        if data_start < len(rows):
            sub_roles: dict[int, str] = {}
            sub_hits = 0
            for c_idx, cell in enumerate(rows[data_start].cells):
                r = _match_header_role(cell)
                if r in ("width", "height", "unit", "quantity", "rate", "amount"):
                    sub_roles[c_idx] = r
                    sub_hits += 1
            if sub_hits >= 1 and not any(
                extract_structure_ids(c) or extract_chainages_from_text(c)
                for c in rows[data_start].cells
                if c
            ):
                for c_idx, r in sub_roles.items():
                    best_roles[c_idx] = r
                    if c_idx < len(headers):
                        sub_txt = rows[data_start].cells[c_idx].strip()
                        headers[c_idx] = f"{headers[c_idx]} {sub_txt}".strip()
                data_start += 1
        return data_start, best_roles, headers

    # Continuation table on a subsequent page with identical column count
    if prev_col_map and rows:
        num_cols = len(rows[0].cells)
        if all(c < num_cols for c in prev_col_map):
            return 0, dict(prev_col_map), []

    return 0, {}, []


def _parse_numeric_cell(cell: str) -> float | None:
    if not cell:
        return None
    cleaned = cell.strip()
    if cleaned in {"-", "--", "NA", "N/A", "nil", "Nil", ""}:
        return None
    val = parse_indian_number(cleaned)
    if val is not None:
        return val
    # Handle cells like "1200 cum"
    m = re.match(r"^([+-]?(?:\d{1,2}(?:,\d{2})*,\d{3}|\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)\s*[A-Za-z.²³/^]+$", cleaned)
    if m:
        return parse_indian_number(m.group(1))
    return None


def _is_total_row(cells: list[str], col_map: dict[int, str]) -> tuple[bool, str]:
    text_cols = [
        cells[c]
        for c, role in col_map.items()
        if role in ("item_code", "serial", "description", "structure_id", "structure_type") and c < len(cells)
    ]
    if not text_cols:
        text_cols = [c for c in cells[:3] if c]
    joined = " ".join(c for c in text_cols if c).strip()
    if not joined:
        return False, ""
    if _TOTAL_RE.search(joined):
        return True, re.sub(r"\s+", " ", joined)
    return False, ""


def _infer_structure_type(sid: str) -> str | None:
    prefix = re.split(r"[-_/ \d]", sid.upper(), maxsplit=1)[0]
    mapping = {
        "MJB": "Major Bridge",
        "MNB": "Minor Bridge",
        "ROB": "Road Over Bridge",
        "RUB": "Road Under Bridge",
        "VUP": "Vehicular Underpass",
        "LVUP": "Light Vehicular Underpass",
        "SVUP": "Small Vehicular Underpass",
        "PUP": "Pedestrian Underpass",
        "CUP": "Cattle Underpass",
        "FOB": "Foot Over Bridge",
        "HPC": "Hume Pipe Culvert",
        "BOX": "Box Culvert",
        "BC": "Box Culvert",
        "SC": "Slab Culvert",
        "CUL": "Culvert",
        "CULV": "Culvert",
    }
    return mapping.get(prefix)


def extract_facts_from_table(
    rows: list[TableRowRecord],
    document_id: str,
    kind: DocKind,
    id_gen: IdGenerator,
    table_id: str,
    prev_col_map: dict[int, str] | None = None,
) -> tuple[list[Fact], dict[int, str] | None]:
    """Extract structured Facts from table rows (PDF or XLSX)."""
    if not rows:
        return [], prev_col_map

    data_start, col_map, _headers = detect_table_schema(rows, prev_col_map=prev_col_map)
    facts: list[Fact] = []

    role_to_col: dict[str, int] = {}
    for c_idx, role in col_map.items():
        role_to_col.setdefault(role, c_idx)

    is_boq_table = kind == DocKind.boq or (
        ("rate" in role_to_col or "amount" in role_to_col)
        and "description" in role_to_col
    )
    is_schedule_table = (
        kind == DocKind.schedule
        or "structure_id" in role_to_col
        or "span" in role_to_col
    )

    # Track merged-down structure context across rows
    last_structure_id: str | None = None

    for r_rec in rows[data_start:]:
        cells = r_rec.cells
        if not any(c.strip() for c in cells):
            continue

        ev_id = r_rec.evidence.id
        merged_flags = r_rec.merged_from_prev

        def get_cell(
            role: str,
            _cells: list[str] = cells,
            _merged: list[bool] = merged_flags,
        ) -> tuple[str, bool]:
            idx = role_to_col.get(role)
            if idx is None or idx >= len(_cells):
                return "", False
            is_merged = _merged[idx] if idx < len(_merged) else False
            return _cells[idx].strip(), is_merged

        # 1. Check BOQ Total Row
        if is_boq_table or kind == DocKind.boq:
            is_tot, tot_label = _is_total_row(cells, col_map)
            if is_tot:
                amt_raw, _ = get_cell("amount")
                amt_val = _parse_numeric_cell(amt_raw)
                if amt_val is None:
                    # Fallback: last numeric cell in the row
                    for c in reversed(cells):
                        v = _parse_numeric_cell(c)
                        if v is not None:
                            amt_val = v
                            break
                if amt_val is not None:
                    facts.append(
                        Fact(
                            id=id_gen.next_ft(),
                            document_id=document_id,
                            kind="total",
                            key=tot_label,
                            value=amt_val,
                            unit="INR",
                            attrs={
                                "label": tot_label,
                                "table_id": table_id,
                                "row": r_rec.row_idx,
                                "total_type": "boq",
                                "doc_kind": kind.value,
                            },
                            evidence_ids=[ev_id],
                        )
                    )
                    continue

        # 2. BOQ Line Item
        if is_boq_table:
            item_code, _ = get_cell("item_code")
            serial_no, _ = get_cell("serial")
            desc, _ = get_cell("description")
            qty_raw, _ = get_cell("quantity")
            unit_raw, _ = get_cell("unit")
            rate_raw, _ = get_cell("rate")
            amt_raw, _ = get_cell("amount")

            qty_val = _parse_numeric_cell(qty_raw)
            rate_val = _parse_numeric_cell(rate_raw)
            amt_val = _parse_numeric_cell(amt_raw)
            norm_unit = normalize_unit(unit_raw) if unit_raw else None

            if (desc or item_code) and (
                qty_val is not None or rate_val is not None or amt_val is not None or norm_unit is not None
            ):
                # Skip section-header-only rows that have no numbers and no unit
                facts.append(
                        Fact(
                            id=id_gen.next_ft(),
                            document_id=document_id,
                            kind="boq_line",
                            key=item_code or f"{table_id}:r{r_rec.row_idx}",
                            value=amt_val if amt_val is not None else qty_val,
                            unit=norm_unit,
                            attrs={
                                "item_code": item_code or None,
                                "serial": serial_no or None,
                                "description": desc,
                                "quantity": qty_val,
                                "unit": norm_unit,
                                "unit_raw": unit_raw or None,
                                "rate": rate_val,
                                "amount": amt_val,
                                "table_id": table_id,
                                "row": r_rec.row_idx,
                                "doc_kind": kind.value,
                            },
                            evidence_ids=[ev_id],
                        )
                    )

        # 3. Technical Schedule Row
        row_sid: str | None = None
        if is_schedule_table:
            serial_no, _ = get_cell("serial")
            sid_raw, sid_merged = get_cell("structure_id")
            if not sid_raw and "structure_id" not in role_to_col:
                # Try finding structure ID in the first couple of text columns (schedule row context)
                for c_txt in cells[:3]:
                    sids = extract_structure_ids(c_txt, require_context=False)
                    if sids:
                        sid_raw = sids[0]
                        break
            if sid_raw and sid_raw not in {"-", "--", "NA", "N/A"}:
                row_sid = sid_raw
                if not sid_merged:
                    last_structure_id = sid_raw
            elif sid_merged and last_structure_id:
                row_sid = last_structure_id

            stype_raw, _ = get_cell("structure_type")
            if not stype_raw:
                desc_raw, _ = get_cell("description")
                stype_raw = desc_raw
            if not stype_raw and row_sid:
                stype_raw = _infer_structure_type(row_sid) or ""

            span_raw, span_merged = get_cell("span")
            span_parsed = parse_span(span_raw) if (span_raw and not span_merged) else None

            dim_raw, dim_merged = get_cell("dimensions")
            dim_parsed = parse_dimensions(dim_raw) if (dim_raw and not dim_merged) else None
            if dim_parsed is None and not dim_merged and span_raw and not span_merged and span_parsed is None:
                dim_parsed = parse_dimensions(span_raw)
            if dim_parsed is None and not dim_merged and ("width" in role_to_col or "height" in role_to_col):
                w_raw, w_merged = get_cell("width")
                h_raw, h_merged = get_cell("height")
                if not (w_merged and h_merged):
                    w_val = _parse_numeric_cell(w_raw)
                    h_val = _parse_numeric_cell(h_raw)
                    if w_val is not None or h_val is not None:
                        dim_parsed = {
                            "raw": f"{w_raw} x {h_raw}".strip(" x"),
                            "width_m": w_val,
                            "height_m": h_val,
                            "unit": "m",
                        }

            ch_raw, ch_merged = get_cell("chainage")
            ch_m: int | None = None
            if ch_raw and not ch_merged:
                ch_m = parse_chainage(ch_raw)
                if ch_m is None:
                    chs = extract_chainages_from_text(ch_raw)
                    if chs:
                        ch_m = chs[0][0]
                if ch_m is None and re.fullmatch(r"\d{1,3}\.\d{1,3}", ch_raw):
                    ch_m = round(float(ch_raw) * 1000)

            qty_raw, _ = get_cell("quantity")
            qty_val = _parse_numeric_cell(qty_raw)
            unit_raw, _ = get_cell("unit")
            norm_unit = normalize_unit(unit_raw) if unit_raw else None

            # Emit structure Fact once per structure row (not repeated when vertically merged)
            if row_sid and not sid_merged:
                struct_attrs: dict[str, Any] = {
                    "type": stype_raw or None,
                    "structure_type": stype_raw or None,
                    "structure_id": row_sid,
                    "span": span_parsed,
                    "dimensions": dim_parsed,
                    "chainage_m": ch_m,
                    "chainage_raw": ch_raw or None,
                    "table_id": table_id,
                    "row": r_rec.row_idx,
                    "doc_kind": kind.value,
                }
                if serial_no:
                    struct_attrs["serial"] = serial_no
                facts.append(
                    Fact(
                        id=id_gen.next_ft(),
                        document_id=document_id,
                        kind="structure",
                        key=row_sid,
                        value=stype_raw or row_sid,
                        unit=None,
                        attrs=struct_attrs,
                        evidence_ids=[ev_id],
                    )
                )

            fact_key = row_sid or f"{table_id}:r{r_rec.row_idx}"
            if span_parsed is not None:
                facts.append(
                    Fact(
                        id=id_gen.next_ft(),
                        document_id=document_id,
                        kind="span",
                        key=fact_key,
                        value=span_parsed["total_span_m"],
                        unit="m",
                        attrs={
                        **span_parsed,
                        "table_id": table_id,
                        "row": r_rec.row_idx,
                        "doc_kind": kind.value,
                        **({"structure_id": row_sid} if row_sid else {}),
                    },
                        evidence_ids=[ev_id],
                    )
                )

            if dim_parsed is not None:
                facts.append(
                    Fact(
                        id=id_gen.next_ft(),
                        document_id=document_id,
                        kind="dimension",
                        key=fact_key,
                        value=dim_parsed.get("raw"),
                        unit=dim_parsed.get("unit"),
                        attrs={
                        **dim_parsed,
                        "dimension_name": "dimension",
                        "table_id": table_id,
                        "row": r_rec.row_idx,
                        "doc_kind": kind.value,
                        **({"structure_id": row_sid} if row_sid else {}),
                    },
                        evidence_ids=[ev_id],
                    )
                )

            if qty_val is not None and not is_boq_table:
                facts.append(
                    Fact(
                        id=id_gen.next_ft(),
                        document_id=document_id,
                        kind="quantity",
                        key=fact_key,
                        value=qty_val,
                        unit=norm_unit,
                        attrs={
                            "raw": qty_raw,
                            "table_id": table_id,
                            "row": r_rec.row_idx,
                            "doc_kind": kind.value,
                            **({"structure_id": row_sid} if row_sid else {}),
                        },
                        evidence_ids=[ev_id],
                    )
                )

            if unit_raw and not is_boq_table and unit_raw not in {"-", "--", "NA", "N/A"}:
                facts.append(
                    Fact(
                        id=id_gen.next_ft(),
                        document_id=document_id,
                        kind="unit",
                        key=fact_key,
                        value=norm_unit or unit_raw,
                        unit=None,
                        attrs={
                            "raw": unit_raw,
                            "table_id": table_id,
                            "row": r_rec.row_idx,
                            "doc_kind": kind.value,
                            **({"structure_id": row_sid} if row_sid else {}),
                        },
                        evidence_ids=[ev_id],
                    )
                )

        # 4. Chainages in ANY non-merged cell of the row
        seen_chainages_in_row: set[int] = set()
        for c_idx, cell in enumerate(cells):
            if not cell:
                continue
            if c_idx < len(merged_flags) and merged_flags[c_idx]:
                continue
            role = col_map.get(c_idx)
            if role == "chainage":
                ch_m = parse_chainage(cell)
                if ch_m is None and re.fullmatch(r"\d{1,3}\.\d{1,3}", cell.strip()):
                    ch_m = round(float(cell.strip()) * 1000)
                if ch_m is not None and ch_m not in seen_chainages_in_row:
                    seen_chainages_in_row.add(ch_m)
                    attrs: dict[str, Any] = {
                        "raw": cell.strip(),
                        "table_id": table_id,
                        "row": r_rec.row_idx,
                        "doc_kind": kind.value,
                    }
                    if row_sid:
                        attrs["structure_id"] = row_sid
                    facts.append(
                        Fact(
                            id=id_gen.next_ft(),
                            document_id=document_id,
                            kind="chainage",
                            key=format_chainage(ch_m),
                            value=ch_m,
                            unit="m",
                            attrs=attrs,
                            evidence_ids=[ev_id],
                        )
                    )
                    continue

            for ch_m, raw_ch in extract_chainages_from_text(cell):
                if ch_m not in seen_chainages_in_row:
                    seen_chainages_in_row.add(ch_m)
                    attrs = {
                        "raw": raw_ch,
                        "table_id": table_id,
                        "row": r_rec.row_idx,
                        "doc_kind": kind.value,
                    }
                    if row_sid:
                        attrs["structure_id"] = row_sid
                    facts.append(
                        Fact(
                            id=id_gen.next_ft(),
                            document_id=document_id,
                            kind="chainage",
                            key=format_chainage(ch_m),
                            value=ch_m,
                            unit="m",
                            attrs=attrs,
                            evidence_ids=[ev_id],
                        )
                    )

    return facts, (col_map if col_map else prev_col_map)
