"""Generate a seeded-error DPR evaluation pack from data/sample/.

Reads files from data/sample/, copies them to an output directory (default
data/seeded/, which is gitignored), applies 8-10 realistic, labelled edits
across XLSX BOQ, regenerated ReportLab PDFs, and DXF drawings, and writes
eval/seeded/ground_truth.json (also gitignored).
"""

from __future__ import annotations

import argparse
import copy
import json
import re
import shutil
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.schemas import DocKind  # noqa: E402
from pipeline.extract.patterns import (  # noqa: E402
    extract_chainages_from_text,
    extract_structure_ids,
    format_chainage,
)
from pipeline.extract.tables import _HEADER_KEYWORDS, _is_total_row, _match_header_role  # noqa: E402
from pipeline.ingest import classify  # noqa: E402
from pipeline.normalize import normalize_unit, parse_indian_number  # noqa: E402

DEFAULT_SAMPLE_DIR = REPO_ROOT / "data" / "sample"
DEFAULT_OUTPUT_DIR = REPO_ROOT / "data" / "seeded"
DEFAULT_GROUND_TRUTH = REPO_ROOT / "eval" / "seeded" / "ground_truth.json"

SUPERSEDED_CODE_REPLACEMENTS: list[tuple[re.Pattern[str], str, str]] = [
    (re.compile(r"\bIRC\s*[:\-]?\s*SP\s*[:\-]?\s*84\s*[-–]\s*2019\b", re.I), "IRC:SP:84-2014", "IRC:SP:84"),
    (re.compile(r"\bIRC\s*[:\-]?\s*SP\s*[:\-]?\s*73\s*[-–]\s*2018\b", re.I), "IRC:SP:73-2015", "IRC:SP:73"),
    (re.compile(r"\bIRC\s*[:\-]?\s*SP\s*[:\-]?\s*87\s*[-–]\s*2019\b", re.I), "IRC:SP:87-2013", "IRC:SP:87"),
    (re.compile(r"\bIRC\s*[:\-]?\s*37\s*[-–]\s*2018\b", re.I), "IRC:37-2012", "IRC:37"),
    (re.compile(r"\bIRC\s*[:\-]?\s*6\s*[-–]\s*2017\b", re.I), "IRC:6-2014", "IRC:6"),
    (re.compile(r"\bIRC\s*[:\-]?\s*112\s*[-–]\s*2020\b", re.I), "IRC:112-2011", "IRC:112"),
    (re.compile(r"\bIRC\s*[:\-]?\s*78\s*[-–]\s*2014\b", re.I), "IRC:78-2000", "IRC:78"),
    (re.compile(r"\bMoRTH\s+(?:5th|Fifth)\s+Revision(?:\s*\(2013\))?\b", re.I), "MoRTH 4th Revision (2001)", "MoRTH"),
]

_GENERIC_CODE_YEAR_RE = re.compile(
    r"\b(IRC\s*[:\-]?\s*(?:SP\s*[:\-]?\s*)?\d+)\s*[-–]\s*(201[5-9]|202[0-6])\b",
    re.IGNORECASE,
)

_COUNT_PHRASE_RE = re.compile(
    r"\b(\d{1,3})\s+(nos?\.?\s+(?:of\s+)?)?"
    r"(major\s+bridges?|minor\s+bridges?|bridges?|box\s+culverts?|slab\s+culverts?|"
    r"hume\s+pipe\s+culverts?|pipe\s+culverts?|culverts?|vups?|lvups?|underpasses?|"
    r"robs?|rubs?|flyovers?|structures?)\b",
    re.IGNORECASE,
)

_SPAN_EXPR_RE = re.compile(
    r"\b(\d{1,2})\s*[xX×]\s*(\d+(?:\.\d+)?)\s*(m|mtr|mtrs|meters?|metres?)\b",
    re.IGNORECASE,
)

_UNIT_MISMATCH_MAP: dict[str, str] = {
    "cum": "sqm",
    "sqm": "cum",
    "mt": "nos",
    "kg": "mt",
    "rm": "cum",
    "m": "km",
    "nos": "cum",
    "km": "m",
    "ha": "sqm",
}


@dataclass
class EditRecord:
    error_id: str
    type: str
    document: str
    page: int
    expected_rule_id: str
    expected_category: str
    expected_severity: str
    description: str
    target_ref: str | None = None
    edit_method: str = "pdf_reportlab_v2"
    sheet: str | None = None
    row: int | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "error_id": self.error_id,
            "type": self.type,
            "document": self.document,
            "page": self.page,
            "expected_rule_id": self.expected_rule_id,
            "expected_category": self.expected_category,
            "expected_severity": self.expected_severity,
            "description": self.description,
            "target_ref": self.target_ref,
            "edit_method": self.edit_method,
        }
        if self.sheet is not None:
            payload["sheet"] = self.sheet
        if self.row is not None:
            payload["row"] = self.row
        return payload


@dataclass
class PdfSpanItem:
    x0: float
    y_baseline: float
    text: str
    font_size: float
    bold: bool = False


@dataclass
class PdfPageModel:
    page_no: int
    width: float
    height: float
    spans: list[PdfSpanItem] = field(default_factory=list)
    lines: list[tuple[float, float, float, float, float]] = field(default_factory=list)
    rects: list[tuple[float, float, float, float, float]] = field(default_factory=list)


def _sanitize_latin1(text: str) -> str:
    replacements = {
        "\u2013": "-",
        "\u2014": "--",
        "\u2018": "'",
        "\u2019": "'",
        "\u201c": '"',
        "\u201d": '"',
        "\u00d7": "x",
        "\u20b9": "Rs. ",
        "\u00b2": "^2",
        "\u00b3": "^3",
        "\u00b0": " deg",
        "\u2022": "*",
        "\u00a0": " ",
    }
    for src, dst in replacements.items():
        text = text.replace(src, dst)
    return text.encode("latin-1", errors="replace").decode("latin-1")


def _extract_pdf_page_models(pdf_path: Path) -> list[PdfPageModel]:
    import pymupdf as fitz

    models: list[PdfPageModel] = []
    with fitz.open(pdf_path) as doc:
        for page_idx, page in enumerate(doc, start=1):
            rect = page.rect
            pm = PdfPageModel(page_no=page_idx, width=float(rect.width), height=float(rect.height))

            # Preserve horizontal/vertical rules and table borders so pdfplumber/fitz still detect tables.
            try:
                for drawing in page.get_drawings():
                    stroke_w = float(drawing.get("width") or 0.5)
                    for item in drawing.get("items", []):
                        op = item[0]
                        if op == "l":
                            p1, p2 = item[1], item[2]
                            pm.lines.append((float(p1.x), float(p1.y), float(p2.x), float(p2.y), stroke_w))
                        elif op == "re":
                            r = item[1]
                            pm.rects.append((float(r.x0), float(r.y0), float(r.x1), float(r.y1), stroke_w))
            except Exception:
                pass

            raw_dict = page.get_text("dict")
            for block in raw_dict.get("blocks", []):
                if block.get("type") != 0:
                    continue
                for line in block.get("lines", []):
                    raw_spans = line.get("spans", [])
                    if not raw_spans:
                        continue
                    # Merge adjacent spans on the same visual line (gap <= 8pt) so tokens like
                    # 'KM 12+450' or '3 x 25 m' remain contiguous for downstream regexes.
                    merged: list[dict[str, Any]] = []
                    for sp in raw_spans:
                        txt = str(sp.get("text") or "")
                        if not txt:
                            continue
                        bbox = sp.get("bbox", [0, 0, 0, 0])
                        origin = sp.get("origin", [bbox[0], bbox[3]])
                        size = float(sp.get("size") or 10.0)
                        flags = int(sp.get("flags") or 0)
                        bold = bool(flags & 16) or ("bold" in str(sp.get("font") or "").lower())

                        if merged and (float(bbox[0]) - merged[-1]["x1"]) <= 8.0 and abs(float(origin[1]) - merged[-1]["y"]) <= 3.0:
                            gap = float(bbox[0]) - merged[-1]["x1"]
                            sep = " " if gap > 1.5 and not merged[-1]["text"].endswith(" ") and not txt.startswith(" ") else ""
                            merged[-1]["text"] += sep + txt
                            merged[-1]["x1"] = max(merged[-1]["x1"], float(bbox[2]))
                        else:
                            merged.append(
                                {
                                    "x0": float(bbox[0]),
                                    "x1": float(bbox[2]),
                                    "y": float(origin[1]),
                                    "text": txt,
                                    "size": size,
                                    "bold": bold,
                                }
                            )

                    for m in merged:
                        if m["text"].strip():
                            pm.spans.append(
                                PdfSpanItem(
                                    x0=m["x0"],
                                    y_baseline=m["y"],
                                    text=m["text"],
                                    font_size=max(5.0, min(m["size"], 48.0)),
                                    bold=m["bold"],
                                )
                            )
            models.append(pm)
    return models


def _render_pdf_v2_reportlab(models: list[PdfPageModel], out_path: Path) -> None:
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(str(out_path))
    for pm in models:
        c.setPageSize((pm.width, pm.height))
        c.setStrokeColorRGB(0.25, 0.25, 0.25)
        for x0, y0, x1, y1, sw in pm.lines:
            c.setLineWidth(max(0.25, min(sw, 2.0)))
            c.line(x0, pm.height - y0, x1, pm.height - y1)
        for x0, y0, x1, y1, sw in pm.rects:
            c.setLineWidth(max(0.25, min(sw, 2.0)))
            w = x1 - x0
            h = y1 - y0
            if w > 0 and h > 0:
                c.rect(x0, pm.height - y1, w, h, stroke=1, fill=0)

        c.setFillColorRGB(0, 0, 0)
        for sp in pm.spans:
            font_name = "Helvetica-Bold" if sp.bold else "Helvetica"
            c.setFont(font_name, sp.font_size)
            y_rl = max(8.0, min(pm.height - 6.0, pm.height - sp.y_baseline))
            c.drawString(sp.x0, y_rl, _sanitize_latin1(sp.text))
        c.showPage()
    c.save()


def _detect_xlsx_columns(ws_rows: list[list[str]]) -> tuple[int, dict[str, int]]:
    best_idx = -1
    best_roles: dict[str, int] = {}
    for idx in range(min(10, len(ws_rows))):
        roles: dict[str, int] = {}
        for c_idx, cell in enumerate(ws_rows[idx]):
            role = _match_header_role(cell)
            if role and role not in roles:
                roles[role] = c_idx
        if len(roles) > len(best_roles):
            best_roles = roles
            best_idx = idx
    return best_idx, best_roles


def _cell_str(val: Any) -> str:
    if val is None:
        return ""
    if isinstance(val, float):
        if val.is_integer():
            return str(int(val))
        return f"{val:.6g}"
    return str(val).strip()


def _apply_xlsx_boq_edits(
    xlsx_path: Path,
    next_error_id: Any,
) -> tuple[list[EditRecord], list[tuple[str, str]]]:
    import openpyxl

    edits: list[EditRecord] = []
    unapplied: list[tuple[str, str]] = []

    # Snapshot cached values from formulas so openpyxl saving never nulls formulas.
    wb_vals = openpyxl.load_workbook(xlsx_path, read_only=False, data_only=True)
    cached_values: dict[tuple[str, int, int], Any] = {}
    try:
        for sname in wb_vals.sheetnames:
            ws_v = wb_vals[sname]
            for r in range(1, (ws_v.max_row or 0) + 1):
                for c in range(1, (ws_v.max_column or 0) + 1):
                    cached_values[(sname, r, c)] = ws_v.cell(r, c).value
    finally:
        wb_vals.close()

    wb = openpyxl.load_workbook(xlsx_path, read_only=False, data_only=False)
    try:
        # Materialize formula values to literal cached numbers where cached values exist
        # so extract_xlsx(..., data_only=True) sees every untouched row and total.
        for sname in wb.sheetnames:
            ws = wb[sname]
            for r in range(1, (ws.max_row or 0) + 1):
                for c in range(1, (ws.max_column or 0) + 1):
                    val = ws.cell(r, c).value
                    if isinstance(val, str) and val.startswith("="):
                        cached = cached_values.get((sname, r, c))
                        if cached is not None:
                            ws.cell(r, c).value = cached

        # Gather candidate sheets with BOQ columns
        sheet_infos: list[dict[str, Any]] = []
        for sname in wb.sheetnames:
            ws = wb[sname]
            rows_str: list[list[str]] = []
            for r in range(1, (ws.max_row or 0) + 1):
                rows_str.append([_cell_str(ws.cell(r, c).value) for c in range(1, (ws.max_column or 0) + 1)])
            hdr_idx, roles = _detect_xlsx_columns(rows_str)
            if hdr_idx < 0 or not ({"rate", "amount"} & set(roles.keys())):
                continue

            data_rows: list[dict[str, Any]] = []
            total_rows: list[dict[str, Any]] = []
            col_map_idx_to_role = {c: role for role, c in roles.items()}
            for r0 in range(hdr_idx + 1, len(rows_str)):
                cells = rows_str[r0]
                if not any(cells):
                    continue
                r1 = r0 + 1
                is_tot, tot_lbl = _is_total_row(cells, col_map_idx_to_role)
                if is_tot and "amount" in roles:
                    amt_v = parse_indian_number(cells[roles["amount"]])
                    if amt_v is None:
                        for c_i in range(len(cells) - 1, -1, -1):
                            amt_v = parse_indian_number(cells[c_i])
                            if amt_v is not None:
                                total_rows.append({"row1": r1, "col1": c_i + 1, "amount": amt_v, "label": tot_lbl})
                                break
                    else:
                        total_rows.append({"row1": r1, "col1": roles["amount"] + 1, "amount": amt_v, "label": tot_lbl})
                    continue

                qty_v = parse_indian_number(cells[roles["quantity"]]) if "quantity" in roles else None
                rate_v = parse_indian_number(cells[roles["rate"]]) if "rate" in roles else None
                amt_v = parse_indian_number(cells[roles["amount"]]) if "amount" in roles else None
                code_v = cells[roles["item_code"]].strip() if "item_code" in roles else ""
                unit_raw = cells[roles["unit"]].strip() if "unit" in roles else ""
                desc_v = cells[roles["description"]].strip() if "description" in roles else ""

                if qty_v is not None and rate_v is not None and amt_v is not None and qty_v > 0 and rate_v > 0:
                    data_rows.append(
                        {
                            "row1": r1,
                            "code": code_v,
                            "desc": desc_v,
                            "qty": qty_v,
                            "unit_raw": unit_raw,
                            "unit_norm": normalize_unit(unit_raw) if unit_raw else None,
                            "rate": rate_v,
                            "amount": amt_v,
                        }
                    )

            if data_rows or total_rows:
                sheet_infos.append(
                    {
                        "name": sname,
                        "ws": ws,
                        "roles": roles,
                        "data_rows": data_rows,
                        "total_rows": total_rows,
                    }
                )

        if not sheet_infos:
            for t in ("boq_line_arithmetic", "boq_total_mismatch", "boq_duplicate_code", "unit_mismatch"):
                unapplied.append((t, f"No BOQ table columns detected in {xlsx_path.name}"))
            return edits, unapplied

        used_rows: set[tuple[str, int]] = set()
        all_totals: list[tuple[dict[str, Any], dict[str, Any]]] = [
            (si, tr) for si in sheet_infos for tr in si["total_rows"]
        ]

        # 1) BOQ line arithmetic: amount != qty * rate
        arith_applied = False
        arith_delta = 0.0
        arith_sheet: dict[str, Any] | None = None
        for si in sheet_infos:
            for dr in si["data_rows"]:
                ws = si["ws"]
                amt_col = si["roles"]["amount"] + 1
                orig_amt = dr["amount"]
                new_amt = round(orig_amt * 1.15, 2)
                if abs(new_amt - orig_amt) < 5.0:
                    new_amt = round(orig_amt + 2500.0, 2)
                ws.cell(dr["row1"], amt_col).value = new_amt
                arith_delta = new_amt - orig_amt
                arith_sheet = si
                used_rows.add((si["name"], dr["row1"]))
                edits.append(
                    EditRecord(
                        error_id=next_error_id(),
                        type="boq_line_arithmetic",
                        document=xlsx_path.name,
                        page=1,
                        expected_rule_id="P2-BOQ-LINE-ARITHMETIC",
                        expected_category="arithmetic",
                        expected_severity="major",
                        description=(
                            f"Corrupted amount on BOQ item {dr['code'] or dr['row1']} in sheet '{si['name']}' "
                            f"(qty {dr['qty']} x rate {dr['rate']} != {new_amt})."
                        ),
                        target_ref=dr["code"] or f"row:{dr['row1']}",
                        edit_method="xlsx_openpyxl",
                        sheet=si["name"],
                        row=dr["row1"] - 1,
                    )
                )
                arith_applied = True
                break
            if arith_applied:
                break
        if not arith_applied:
            unapplied.append(("boq_line_arithmetic", f"No numeric BOQ data row found in {xlsx_path.name}"))

        # If we have >=2 total rows, keep the arithmetic sheet's local total consistent with the corrupted line
        # so BOQ total mismatch is tested cleanly on a distinct total row.
        reserved_total: tuple[str, int] | None = None
        if arith_applied and arith_sheet and len(all_totals) >= 2 and arith_sheet["total_rows"]:
            tr0 = arith_sheet["total_rows"][0]
            arith_sheet["ws"].cell(tr0["row1"], tr0["col1"]).value = round(tr0["amount"] + arith_delta, 2)
            reserved_total = (arith_sheet["name"], tr0["row1"])

        # 2) BOQ total mismatch: stated total != sum of line amounts
        total_applied = False
        for si, tr in all_totals:
            if reserved_total == (si["name"], tr["row1"]):
                continue
            orig_tot = tr["amount"]
            new_tot = round(orig_tot * 0.91, 2)
            if abs(new_tot - orig_tot) < 100.0:
                new_tot = round(orig_tot + 150000.0, 2)
            si["ws"].cell(tr["row1"], tr["col1"]).value = new_tot
            edits.append(
                EditRecord(
                    error_id=next_error_id(),
                    type="boq_total_mismatch",
                    document=xlsx_path.name,
                    page=1,
                    expected_rule_id="P2-BOQ-TOTAL-MISMATCH",
                    expected_category="arithmetic",
                    expected_severity="major",
                    description=(
                        f"Modified stated BOQ total '{tr['label']}' in sheet '{si['name']}' "
                        f"from {orig_tot} to {new_tot} without changing line amounts."
                    ),
                    target_ref=tr["label"],
                    edit_method="xlsx_openpyxl",
                    sheet=si["name"],
                    row=tr["row1"] - 1,
                )
            )
            total_applied = True
            break
        if not total_applied:
            unapplied.append(("boq_total_mismatch", f"No BOQ total row found in {xlsx_path.name}"))

        # 3) Unit mismatch: change unit on an untouched row to an incompatible unit
        unit_applied = False
        for si in sheet_infos:
            if "unit" not in si["roles"]:
                continue
            unit_col = si["roles"]["unit"] + 1
            for dr in si["data_rows"]:
                if (si["name"], dr["row1"]) in used_rows:
                    continue
                norm_u = dr["unit_norm"]
                if not norm_u or norm_u not in _UNIT_MISMATCH_MAP:
                    continue
                bad_unit = _UNIT_MISMATCH_MAP[norm_u]
                si["ws"].cell(dr["row1"], unit_col).value = bad_unit
                used_rows.add((si["name"], dr["row1"]))
                edits.append(
                    EditRecord(
                        error_id=next_error_id(),
                        type="unit_mismatch",
                        document=xlsx_path.name,
                        page=1,
                        expected_rule_id="P1-UNIT-MISMATCH",
                        expected_category="arithmetic",
                        expected_severity="minor",
                        description=(
                            f"Changed unit on BOQ item {dr['code'] or dr['row1']} in sheet '{si['name']}' "
                            f"from '{dr['unit_raw']}' to incompatible unit '{bad_unit}'."
                        ),
                        target_ref=dr["code"] or f"row:{dr['row1']}",
                        edit_method="xlsx_openpyxl",
                        sheet=si["name"],
                        row=dr["row1"] - 1,
                    )
                )
                unit_applied = True
                break
            if unit_applied:
                break
        if not unit_applied:
            unapplied.append(("unit_mismatch", f"No suitable BOQ row with mappable unit found in {xlsx_path.name}"))

        # 4) Duplicate BOQ item code with a different quantity (insert before first total row if present)
        dup_applied = False
        for si in sheet_infos:
            if "item_code" not in si["roles"]:
                continue
            for dr in si["data_rows"]:
                if (si["name"], dr["row1"]) in used_rows or not dr["code"]:
                    continue
                ws = si["ws"]
                insert_at = si["total_rows"][0]["row1"] if si["total_rows"] else (ws.max_row + 1)
                ws.insert_rows(insert_at, 1)
                # Copy cell values from source row (row1 may shift if insert_at <= dr['row1'], though total is after data)
                src_row = dr["row1"] if dr["row1"] < insert_at else dr["row1"] + 1
                for c in range(1, (ws.max_column or 0) + 1):
                    ws.cell(insert_at, c).value = ws.cell(src_row, c).value
                new_qty = round(dr["qty"] * 1.4, 2)
                if new_qty == dr["qty"]:
                    new_qty = dr["qty"] + 10.0
                new_amt = round(new_qty * dr["rate"], 2)
                ws.cell(insert_at, si["roles"]["quantity"] + 1).value = new_qty
                ws.cell(insert_at, si["roles"]["amount"] + 1).value = new_amt

                # If this sheet's total was NOT the intentionally corrupted total, keep it balanced
                if si["total_rows"]:
                    tr_row_shifted = si["total_rows"][0]["row1"] + 1
                    tr_col = si["total_rows"][0]["col1"]
                    if not (total_applied and si["name"] == all_totals[-1][0]["name"]):
                        cur_tot = parse_indian_number(_cell_str(ws.cell(tr_row_shifted, tr_col).value))
                        if cur_tot is not None:
                            ws.cell(tr_row_shifted, tr_col).value = round(cur_tot + new_amt, 2)

                edits.append(
                    EditRecord(
                        error_id=next_error_id(),
                        type="boq_duplicate_code",
                        document=xlsx_path.name,
                        page=1,
                        expected_rule_id="P2-BOQ-DUPLICATE-CODE",
                        expected_category="arithmetic",
                        expected_severity="major",
                        description=(
                            f"Inserted duplicate BOQ item code '{dr['code']}' in sheet '{si['name']}' "
                            f"with modified quantity {new_qty} (original {dr['qty']})."
                        ),
                        target_ref=dr["code"],
                        edit_method="xlsx_openpyxl",
                        sheet=si["name"],
                        row=insert_at - 1,
                    )
                )
                dup_applied = True
                break
            if dup_applied:
                break
        if not dup_applied:
            unapplied.append(("boq_duplicate_code", f"No BOQ item code row available to duplicate in {xlsx_path.name}"))

        wb.save(xlsx_path)
    finally:
        wb.close()

    return edits, unapplied


def _apply_drawing_edit(
    drawing_files: list[tuple[Path, DocKind]],
    known_schedule_ids: set[str],
    next_error_id: Any,
) -> tuple[EditRecord | None, str | None]:
    # Prefer DXF files first
    for path, _ in drawing_files:
        if path.suffix.lower() != ".dxf":
            continue
        import ezdxf

        doc = ezdxf.readfile(str(path))
        layouts = [doc.modelspace()]
        for name in sorted(doc.layouts.names()):
            if name.lower() != "model":
                layouts.append(doc.layouts.get(name))

        candidates: list[tuple[Any, Any, str, str]] = []
        for layout in layouts:
            for entity in list(layout):
                if entity.dxftype() not in ("TEXT", "MTEXT"):
                    continue
                txt = (
                    str(entity.dxf.text or "")
                    if entity.dxftype() == "TEXT"
                    else str(entity.plain_text() or "")
                )
                for sid in extract_structure_ids(txt):
                    candidates.append((layout, entity, sid, txt))

        # Prefer a structure ID also present in schedule/report
        chosen_sid: str | None = None
        for _, _, sid, _ in candidates:
            if sid.upper() in known_schedule_ids:
                chosen_sid = sid
                break
        if chosen_sid is None and candidates:
            chosen_sid = candidates[0][2]

        if chosen_sid:
            removed = 0
            for layout, entity, sid, _ in candidates:
                if sid.upper() == chosen_sid.upper():
                    layout.delete_entity(entity)
                    removed += 1
            if removed > 0:
                doc.saveas(str(path))
                return (
                    EditRecord(
                        error_id=next_error_id(),
                        type="struct_missing_in_drawing",
                        document=path.name,
                        page=1,
                        expected_rule_id="P1-STRUCT-MISSING-IN-DRAWING",
                        expected_category="cross_document",
                        expected_severity="critical",
                        description=(
                            f"Removed {removed} drawing label entity/entities for structure '{chosen_sid}' "
                            f"from {path.name}."
                        ),
                        target_ref=chosen_sid,
                        edit_method="dxf_ezdxf",
                    ),
                    None,
                )

    # Fallback: PDF drawing regenerated via reportlab
    for path, _ in drawing_files:
        if path.suffix.lower() != ".pdf":
            continue
        models = _extract_pdf_page_models(path)
        chosen_sid = None
        chosen_page = 1
        for pm in models:
            for sp in pm.spans:
                for sid in extract_structure_ids(sp.text):
                    if not known_schedule_ids or sid.upper() in known_schedule_ids:
                        chosen_sid = sid
                        chosen_page = pm.page_no
                        break
                if chosen_sid:
                    break
            if chosen_sid:
                break

        if chosen_sid:
            sid_re = re.compile(re.escape(chosen_sid), re.IGNORECASE)
            for pm in models:
                new_spans: list[PdfSpanItem] = []
                for sp in pm.spans:
                    if sid_re.search(sp.text):
                        updated = re.sub(r"\s{2,}", " ", sid_re.sub("", sp.text)).strip(" -:,|")
                        if updated:
                            sp.text = updated
                            new_spans.append(sp)
                    else:
                        new_spans.append(sp)
                pm.spans = new_spans
            _render_pdf_v2_reportlab(models, path)
            return (
                EditRecord(
                    error_id=next_error_id(),
                    type="struct_missing_in_drawing",
                    document=path.name,
                    page=chosen_page,
                    expected_rule_id="P1-STRUCT-MISSING-IN-DRAWING",
                    expected_category="cross_document",
                    expected_severity="critical",
                    description=f"Omitted drawing label for structure '{chosen_sid}' in regenerated {path.name}.",
                    target_ref=chosen_sid,
                    edit_method="pdf_reportlab_v2",
                ),
                None,
            )

    return None, "No drawing file (.dxf or .pdf) with extractable structure labels found"


def _apply_pdf_narrative_edits(
    pdf_files: list[tuple[Path, DocKind]],
    next_error_id: Any,
) -> tuple[list[EditRecord], list[tuple[str, str]]]:
    edits: list[EditRecord] = []
    unapplied: list[tuple[str, str]] = []

    # Prioritize dpr_report PDFs first, then schedule PDFs
    ordered_pdfs = sorted(
        pdf_files,
        key=lambda item: (0 if item[1] == DocKind.dpr_report else 1, item[0].name),
    )
    if not ordered_pdfs:
        for t in ("chainage_typo", "structure_count_mismatch", "span_mismatch", "superseded_code_citation"):
            unapplied.append((t, "No DPR report or schedule PDF available to edit"))
        return edits, unapplied

    models_by_path: dict[Path, list[PdfPageModel]] = {
        path: _extract_pdf_page_models(path) for path, _ in ordered_pdfs
    }
    dirty_paths: set[Path] = set()
    used_spans: set[tuple[Path, int, int]] = set()

    # 1) Chainage typo: shift an existing chainage by +45 m (beyond 10 m tolerance)
    ch_applied = False
    for path, _ in ordered_pdfs:
        for pm in models_by_path[path]:
            for idx, sp in enumerate(pm.spans):
                if (path, pm.page_no, idx) in used_spans:
                    continue
                chs = extract_chainages_from_text(sp.text)
                if not chs:
                    continue
                ch_m, ch_raw = chs[0]
                new_m = ch_m + 45
                new_ch_str = format_chainage(new_m)
                if not re.search(r"\bKM\b", ch_raw, re.I):
                    new_ch_str = f"{new_m // 1000}+{new_m % 1000:03d}"
                sp.text = sp.text.replace(ch_raw, new_ch_str, 1)
                used_spans.add((path, pm.page_no, idx))
                dirty_paths.add(path)
                sids = extract_structure_ids(sp.text)
                edits.append(
                    EditRecord(
                        error_id=next_error_id(),
                        type="chainage_typo",
                        document=path.name,
                        page=pm.page_no,
                        expected_rule_id="P1-CHAINAGE-MISMATCH",
                        expected_category="cross_document",
                        expected_severity="minor",
                        description=(
                            f"Introduced +45 m chainage typo on page {pm.page_no} of {path.name}: "
                            f"'{ch_raw}' -> '{new_ch_str}'."
                        ),
                        target_ref=sids[0] if sids else new_ch_str,
                        edit_method="pdf_reportlab_v2",
                    )
                )
                ch_applied = True
                break
            if ch_applied:
                break
        if ch_applied:
            break
    if not ch_applied:
        unapplied.append(("chainage_typo", "No chainage expression found in DPR/schedule PDFs"))

    # 2) Structure count mismatch
    cnt_applied = False
    for path, _ in ordered_pdfs:
        for pm in models_by_path[path]:
            for idx, sp in enumerate(pm.spans):
                if (path, pm.page_no, idx) in used_spans:
                    continue
                m = _COUNT_PHRASE_RE.search(sp.text)
                if not m:
                    continue
                orig_n = int(m.group(1))
                new_n = orig_n + 2 if orig_n < 10 else max(1, orig_n - 2)
                start, end = m.span(1)
                sp.text = sp.text[:start] + str(new_n) + sp.text[end:]
                used_spans.add((path, pm.page_no, idx))
                dirty_paths.add(path)
                edits.append(
                    EditRecord(
                        error_id=next_error_id(),
                        type="structure_count_mismatch",
                        document=path.name,
                        page=pm.page_no,
                        expected_rule_id="P1-COUNT-MISMATCH",
                        expected_category="cross_document",
                        expected_severity="major",
                        description=(
                            f"Altered stated structure count for '{m.group(3)}' on page {pm.page_no} "
                            f"of {path.name} from {orig_n} to {new_n}."
                        ),
                        target_ref=m.group(3),
                        edit_method="pdf_reportlab_v2",
                    )
                )
                cnt_applied = True
                break
            if cnt_applied:
                break
        if cnt_applied:
            break
    if not cnt_applied:
        unapplied.append(("structure_count_mismatch", "No '<N> <structure type>' count phrase found in PDFs"))

    # 3) Span mismatch
    span_applied = False
    for path, _ in ordered_pdfs:
        for pm in models_by_path[path]:
            for idx, sp in enumerate(pm.spans):
                if (path, pm.page_no, idx) in used_spans:
                    continue
                m = _SPAN_EXPR_RE.search(sp.text)
                if not m:
                    continue
                orig_span_txt = m.group(0)
                cnt = int(m.group(1))
                val = float(m.group(2))
                unit = m.group(3)
                new_val = val + 5.0 if val >= 10 else val + 2.0
                new_val_str = str(int(new_val)) if new_val.is_integer() else f"{new_val:g}"
                new_span_txt = f"{cnt} x {new_val_str} {unit}"
                sp.text = sp.text[:m.start()] + new_span_txt + sp.text[m.end():]
                used_spans.add((path, pm.page_no, idx))
                dirty_paths.add(path)
                sids = extract_structure_ids(sp.text)
                edits.append(
                    EditRecord(
                        error_id=next_error_id(),
                        type="span_mismatch",
                        document=path.name,
                        page=pm.page_no,
                        expected_rule_id="P1-SPAN-DIM-MISMATCH",
                        expected_category="cross_document",
                        expected_severity="major",
                        description=(
                            f"Modified span expression on page {pm.page_no} of {path.name}: "
                            f"'{orig_span_txt}' -> '{new_span_txt}'."
                        ),
                        target_ref=sids[0] if sids else new_span_txt,
                        edit_method="pdf_reportlab_v2",
                    )
                )
                span_applied = True
                break
            if span_applied:
                break
        if span_applied:
            break
    if not span_applied:
        unapplied.append(("span_mismatch", "No '<N> x <L> m' span arrangement found in PDFs"))

    # 4) Superseded code citation
    code_applied = False
    for path, _ in ordered_pdfs:
        for pm in models_by_path[path]:
            for idx, sp in enumerate(pm.spans):
                if (path, pm.page_no, idx) in used_spans:
                    continue
                matched_replacement: tuple[str, str, str] | None = None
                for pat, old_ed, code_label in SUPERSEDED_CODE_REPLACEMENTS:
                    m = pat.search(sp.text)
                    if m:
                        matched_replacement = (m.group(0), old_ed, code_label)
                        sp.text = pat.sub(old_ed, sp.text, count=1)
                        break
                if matched_replacement is None:
                    gm = _GENERIC_CODE_YEAR_RE.search(sp.text)
                    if gm:
                        orig = gm.group(0)
                        code_part = re.sub(r"\s+", "", gm.group(1)).upper()
                        old_yr = int(gm.group(2)) - 6
                        old_ed = f"{code_part}-{old_yr}"
                        matched_replacement = (orig, old_ed, code_part)
                        sp.text = sp.text[:gm.start()] + old_ed + sp.text[gm.end():]
                if matched_replacement:
                    orig, old_ed, code_label = matched_replacement
                    used_spans.add((path, pm.page_no, idx))
                    dirty_paths.add(path)
                    edits.append(
                        EditRecord(
                            error_id=next_error_id(),
                            type="superseded_code_citation",
                            document=path.name,
                            page=pm.page_no,
                            expected_rule_id="P5-CODE-EDITION-DRIFT",
                            expected_category="code_reference",
                            expected_severity="advisory",
                            description=(
                                f"Replaced code citation '{orig}' with superseded edition '{old_ed}' "
                                f"on page {pm.page_no} of {path.name}."
                            ),
                            target_ref=code_label,
                            edit_method="pdf_reportlab_v2",
                        )
                    )
                    code_applied = True
                    break
            if code_applied:
                break
        if code_applied:
            break
    if not code_applied:
        unapplied.append(("superseded_code_citation", "No versioned IRC/MoRTH citation found in PDFs"))

    for path in dirty_paths:
        _render_pdf_v2_reportlab(models_by_path[path], path)

    return edits, unapplied


def _collect_schedule_structure_ids(files: list[tuple[Path, DocKind]]) -> set[str]:
    sids: set[str] = set()
    import pymupdf as fitz

    for path, kind in files:
        if kind not in (DocKind.schedule, DocKind.dpr_report):
            continue
        if path.suffix.lower() == ".pdf":
            with fitz.open(path) as doc:
                for page in doc:
                    for sid in extract_structure_ids(page.get_text("text") or ""):
                        sids.add(sid.upper())
        elif path.suffix.lower() in (".xlsx", ".xlsm"):
            import openpyxl

            wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
            try:
                for sname in wb.sheetnames:
                    ws = wb[sname]
                    for row in ws.iter_rows(values_only=True):
                        txt = " ".join(str(c) for c in row if c is not None)
                        for sid in extract_structure_ids(txt):
                            sids.add(sid.upper())
            finally:
                wb.close()
    return sids


def generate_seeded_pack(
    sample_dir: Path = DEFAULT_SAMPLE_DIR,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    ground_truth_path: Path = DEFAULT_GROUND_TRUTH,
) -> dict[str, Any]:
    """Copy data/sample/ to output_dir, apply labelled edits, and write ground_truth.json."""
    sample_dir = Path(sample_dir)
    output_dir = Path(output_dir)
    ground_truth_path = Path(ground_truth_path)

    if not sample_dir.exists():
        raise FileNotFoundError(f"Sample directory does not exist: {sample_dir}")

    sample_files = sorted(
        [p for p in sample_dir.iterdir() if p.is_file() and not p.name.startswith(".")],
        key=lambda p: p.name,
    )
    if not sample_files:
        raise FileNotFoundError(f"Sample directory is empty: {sample_dir}")

    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    copied_classified: list[tuple[Path, DocKind]] = []
    for src in sample_files:
        dst = output_dir / src.name
        shutil.copy2(src, dst)
        copied_classified.append((dst, classify(dst)))

    counter = 0

    def next_error_id() -> str:
        nonlocal counter
        counter += 1
        return f"ERR-{counter:03d}"

    all_edits: list[EditRecord] = []
    unapplied: list[dict[str, str]] = []

    # 1. XLSX BOQ edits (4 types)
    xlsx_boqs = [
        (p, k)
        for p, k in copied_classified
        if p.suffix.lower() in {".xlsx", ".xlsm"} and k == DocKind.boq
    ]
    if not xlsx_boqs:
        xlsx_boqs = [
            (p, k)
            for p, k in copied_classified
            if p.suffix.lower() in {".xlsx", ".xlsm"} and k != DocKind.reference
        ]

    if xlsx_boqs:
        boq_edits, boq_unapplied = _apply_xlsx_boq_edits(xlsx_boqs[0][0], next_error_id)
        all_edits.extend(boq_edits)
        for t, reason in boq_unapplied:
            unapplied.append({"type": t, "reason": reason})
    else:
        for t in ("boq_line_arithmetic", "boq_total_mismatch", "boq_duplicate_code", "unit_mismatch"):
            unapplied.append({"type": t, "reason": "No XLSX BOQ file present in sample pack"})

    # 2. PDF DPR/Schedule edits (4 types, regenerated via reportlab)
    narrative_pdfs = [
        (p, k)
        for p, k in copied_classified
        if p.suffix.lower() == ".pdf" and k in (DocKind.dpr_report, DocKind.schedule, DocKind.other)
    ]
    pdf_edits, pdf_unapplied = _apply_pdf_narrative_edits(narrative_pdfs, next_error_id)
    all_edits.extend(pdf_edits)
    for t, reason in pdf_unapplied:
        unapplied.append({"type": t, "reason": reason})

    # 3. Drawing label removal (1 type)
    drawing_files = [(p, k) for p, k in copied_classified if k == DocKind.drawing]
    known_sids = _collect_schedule_structure_ids(copied_classified)
    drg_edit, drg_err = _apply_drawing_edit(drawing_files, known_sids, next_error_id)
    if drg_edit is not None:
        all_edits.append(drg_edit)
    elif drg_err:
        unapplied.append({"type": "struct_missing_in_drawing", "reason": drg_err})

    payload: dict[str, Any] = {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "sample_file_count": len(sample_files),
        "seeded_file_count": len(copied_classified),
        "errors": [copy.deepcopy(e.to_dict()) for e in all_edits],
    }
    if unapplied:
        payload["unapplied_types"] = unapplied

    ground_truth_path.parent.mkdir(parents=True, exist_ok=True)
    ground_truth_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser(description="Create seeded-error DPR evaluation pack from data/sample/.")
    parser.add_argument("--sample-dir", type=Path, default=DEFAULT_SAMPLE_DIR)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--ground-truth", type=Path, default=DEFAULT_GROUND_TRUTH)
    args = parser.parse_args()

    try:
        result = generate_seeded_pack(
            sample_dir=args.sample_dir,
            output_dir=args.output_dir,
            ground_truth_path=args.ground_truth,
        )
    except FileNotFoundError as exc:
        print(f"SKIPPED: {exc}", file=sys.stderr)
        return 2

    print(
        f"Generated {len(result['errors'])} seeded error(s) across {result['seeded_file_count']} file(s) "
        f"into {args.output_dir} -> {args.ground_truth}"
    )
    if result.get("unapplied_types"):
        print(f"Warnings ({len(result['unapplied_types'])} unapplied type(s)):")
        for item in result["unapplied_types"]:
            print(f"  - {item['type']}: {item['reason']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
