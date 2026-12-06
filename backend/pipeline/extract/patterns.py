from __future__ import annotations

import re
from typing import Any

from pipeline.normalize import normalize_unit, parse_chainage, parse_indian_number

# Match explicit chainage notations inside prose, tables, and CAD labels.
# Avoid matching highway numbers (NH-44), codes (IS-456), or speeds (100 km/h).
_CHAINAGE_SPAN_RE = re.compile(
    r"(?<![A-Za-z0-9/])"
    r"(?:"
    r"(?:(?:ch(?:ainage)?\.?|km\.?)\s*[:\-]?\s*\d{1,4}\s*\+\s*\d{1,3}(?:\.\d+)?\s*(?:m(?:tr)?|km)?)"
    r"|(?:(?:ch(?:ainage)?\.?\s*[:\-]?\s*)?km\.?\s*[:\-]?\s*\d{1,4}(?:\.\d+)?(?!(?:\s*(?:/|p\s*h|sq|2|²))))"
    r"|(?:\b\d{1,4}\s*\+\s*\d{3}(?:\.\d+)?\s*(?:m(?:tr)?|km)?\b)"
    r"|(?:ch(?:ainage)?\.?\s*[:\-]?\s*\d{1,4}(?:\.\d+)?\s*km\b)"
    r")",
    re.IGNORECASE,
)

# Structure IDs like MJB-1, MNB-02, VUP-1, LVUP-2, ROB-1, RUB-1, HPC-12, BOX-03, CD-14, B-01, C-05
# Uses strict token boundaries so substrings inside codes/paths/decimals (e.g. NH-753B-01, B-10.5) are ignored.
_STRUCTURE_ID_RE = re.compile(
    r"(?<![A-Za-z0-9\-_/.])("
    r"(?:MJB|MNB|ROB|RUB|VUP|LVUP|SVUP|PUP|CUP|FOB|HPC|CULV|BOX|STR|FLY)"
    r"(?:[-_/ ]?\d{1,4}[A-Z]?)"
    r"|"
    r"(?:BC|SC|CD|BR|CUL|INT|OB|UB|PB|CB|SWD|B|C)"
    r"(?:[-_/]\d{1,4}[A-Z]?)"
    r")(?![A-Za-z0-9\-_/]|\.\d|\.[A-Za-z])",
    re.IGNORECASE,
)

_NON_STRUCTURE_PREFIX_RE = re.compile(
    r"(?:^|[\s(,;:])("
    r"appendix|appendices|annexure|annex|schedule|sched\.?|table|figure|fig\.?|"
    r"section|sec\.?|clause|cl\.?|item|part|volume|vol\.?|sheet|plate|"
    r"exhibit|drawing|drg\.?|dwg\.?|rev\.?|revision|page|pg\.?|ref\.?|"
    r"nh|sh|mdr|odr|vr|is|irc|morth|plot|house|flat|block|sector|shop|unit"
    r")\s*[-–:.]?\s*$",
    re.IGNORECASE,
)

_TITLE_BLOCK_RE = re.compile(
    r"\b("
    r"ind\.?\s*estate|industrial\s+estate|krishna\s+ind\.?|gidc|bidc|midc|"
    r"pvt\.?\s*ltd\.?|private\s+limited|consultants?|dpr\s+consultant|"
    r"drawn\s+by|checked\s+by|designed\s+by|approved\s+by|"
    r"drawing\s+no\.?|drg\.?\s*no\.?|dwg\.?\s*no\.?|sheet\s+no\.?|"
    r"title\s+block|tcs\s+title|tcs\s+location|scale\s*:|"
    r"client\s*:|authority\s*:|opp\.|opposite|vadodara|ahmedabad|gujarat|"
    r"pin\s*[-:]?\s*\d{6}"
    r")\b",
    re.IGNORECASE,
)

_STRUCTURE_CONTEXT_KW_RE = re.compile(
    r"\b(?:structures?|bridges?|culverts?)\b",
    re.IGNORECASE,
)

_SPAN_MULT_RE = re.compile(
    r"(?<![.\d])(\d{1,3})\s*[xX×]\s*(\d+(?:\.\d+)?)\s*(m|mtr|mtrs|meter|metre|meters|metres|mm)?\b",
    re.IGNORECASE,
)

_SPAN_SINGLE_UNIT_RE = re.compile(
    r"(?<![.\d+])(\d+(?:\.\d+)?)\s*(m|mtr|mtrs|meter|metre|meters|metres)\b",
    re.IGNORECASE,
)

_SPAN_BARE_NUM_RE = re.compile(r"^\d+(?:\.\d+)?$")

_DIA_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(mm|m|cm)\s*(?:dia(?:meter)?|ø|phi)\b"
    r"|(?:dia(?:meter)?|ø)\s*[:=]?\s*(\d+(?:\.\d+)?)\s*(mm|m|cm)\b",
    re.IGNORECASE,
)

_CELL_DIM_RE = re.compile(
    r"(?:(\d+)\s*(?:cell|vent|barrel)s?\s*(?:of\s*)?)?"
    r"(\d+(?:\.\d+)?)\s*(m|mm|cm)?\s*[xX×]\s*(\d+(?:\.\d+)?)\s*(m|mm|cm)?(?:\s*[xX×]\s*(\d+(?:\.\d+)?)\s*(m|mm|cm)?)?",
    re.IGNORECASE,
)

_REF_CODE_RE = re.compile(
    r"\b("
    r"(?i:IRC)\s*[:\-]?\s*(?:(?i:SP)\s*[:\-]?\s*)?\d+(?:\s*[-–]\s*\d{4})?"
    r"|(?i:MoRTH)(?:\s+\d+(?:th|rd|nd|st)\s+(?i:Revision))?"
    r"|IS\s*[:\-]?\s*\d{3,5}"
    r")\b"
)

_PROSE_CITATION_RE = re.compile(
    r"\b("
    r"(?i:IRC)\s*[:\-]?\s*(?:(?i:SP)\s*[:\-]?\s*)?\d+"
    r"(?:\s*[-–]\s*(?:19|20)\d{2})?"
    r"(?:\s*\(\s*(?:19|20)\d{2}(?:\s*(?i:edition|ed\.?))?\s*\))?"
    r"|(?i:MoRTH)(?:\s*[-–]\s*(?:19|20)\d{2}|\s*\(?\s*(?:First|Second|Third|Fourth|Fifth|Sixth|1st|2nd|3rd|4th|5th|6th)\s+(?i:Revision)(?:[,\s]*(?:19|20)\d{2})?\s*\)?|\s*(?i:Specifications)?\s*\(\s*(?:19|20)\d{2}\s*\))?"
    r"|IS\s*[:\-]?\s*\d{3,5}(?:\s*[-–:]\s*(?:19|20)\d{2})?(?:\s*\(\s*(?:19|20)\d{2}(?:\s*(?i:edition|ed\.?))?\s*\))?"
    r")\b"
)

_LEADING_CLAUSE_RE = re.compile(
    r"(?:(?:Clause|Cl\.?|Section|Sec\.?|Table)\s+(\d+(?:\.\d+){0,4}[A-Z]?))\s+(?:of|under|in)\s+$",
    re.IGNORECASE,
)
_TRAILING_CLAUSE_RE = re.compile(
    r"^\s*[,(\-]?\s*(?:Clause|Cl\.?|Section|Sec\.?|Table)\s+(\d+(?:\.\d+){0,4}[A-Z]?)",
    re.IGNORECASE,
)

_DIM_3D_RE = re.compile(
    r"(?:(\d{1,2})\s*(?:cell|vent|barrel)s?\s*(?:of\s*)?)?"
    r"(\d+(?:\.\d+)?)\s*(m|mm|cm)?\s*[xX×]\s*(\d+(?:\.\d+)?)\s*(m|mm|cm)?\s*[xX×]\s*(\d+(?:\.\d+)?)\s*(m|mm|cm)\b",
    re.IGNORECASE,
)
_DIM_2D_EXPLICIT_RE = re.compile(
    r"(?:(\d{1,2})\s*(?:cell|vent|barrel)s?\s*(?:of\s*)?)?"
    r"(\d+\.\d+)\s*(m|mm|cm)?\s*[xX×]\s*(\d+(?:\.\d+)?)\s*(m|mm|cm)\b"
    r"|(?:cell|vent|barrel|opening|box(?:\s+size)?|clear\s+opening|size)\s*(?:of|:|=)?\s*"
    r"(\d+(?:\.\d+)?)\s*(m|mm|cm)?\s*[xX×]\s*(\d+(?:\.\d+)?)\s*(m|mm|cm)\b",
    re.IGNORECASE,
)
_SPAN_PROSE_MULT_RE = re.compile(
    r"(?<![.\d])(\d{1,3})\s*[xX×]\s*(\d+(?:\.\d+)?)\s*(m|mtr|mtrs|meter|metre|meters|metres|mm)\b"
    r"(?:\s*[+,&]\s*\d{1,3}\s*[xX×]\s*\d+(?:\.\d+)?\s*(?:m|mtr|mtrs|meter|metre|meters|metres|mm)?\b)*",
    re.IGNORECASE,
)
_SPAN_PROSE_WORDS_RE = re.compile(
    r"\b(\d{1,3})\s+spans?\s+(?:of\s+)?(\d+(?:\.\d+)?)\s*(m|mtr|mtrs|meter|metre|meters|metres)\b"
    r"|\b(?:single\s+span|clear\s+span|effective\s+span|span\s+(?:length|arrangement)?)\s*(?:of|is|:|=)?\s*(\d+(?:\.\d+)?)\s*(m|mtr|mtrs|meter|metre|meters|metres)\b",
    re.IGNORECASE,
)

_STRUCTURE_TYPE_SPECS: list[tuple[str, str]] = [
    (r"hume\s+pipe\s+culverts?|pipe\s+culverts?|HPCs?", "Hume Pipe Culvert"),
    (r"box\s+culverts?", "Box Culvert"),
    (r"slab\s+culverts?", "Slab Culvert"),
    (r"arch\s+culverts?", "Arch Culvert"),
    (r"major\s+bridges?|MJBs?", "Major Bridge"),
    (r"minor\s+bridges?|MNBs?", "Minor Bridge"),
    (r"road\s+over\s+bridges?|ROBs?", "Road Over Bridge"),
    (r"road\s+under\s+bridges?|RUBs?", "Road Under Bridge"),
    (r"light\s+vehicular\s+underpass(?:es)?|LVUPs?", "Light Vehicular Underpass"),
    (r"small\s+vehicular\s+underpass(?:es)?|SVUPs?", "Small Vehicular Underpass"),
    (r"vehicular\s+underpass(?:es)?|VUPs?", "Vehicular Underpass"),
    (r"pedestrian\s+underpass(?:es)?|PUPs?", "Pedestrian Underpass"),
    (r"cattle\s+underpass(?:es)?|CUPs?", "Cattle Underpass"),
    (r"foot\s+over\s+bridges?|FOBs?", "Foot Over Bridge"),
    (r"flyovers?", "Flyover"),
    (r"culverts?", "Culvert"),
]
_STYPE_ALT = "|".join(f"(?P<st{i}>{pat})" for i, (pat, _) in enumerate(_STRUCTURE_TYPE_SPECS))
_STYPE_BEFORE_RE = re.compile(
    rf"(?<![.\d\-/])\b(\d{{1,4}})\s+(?:(?:nos?\.?|numbers?)\s*(?:of\s+)?)?(?:{_STYPE_ALT})\b(?![\-_/]?\d)",
    re.IGNORECASE,
)
_STYPE_AFTER_RE = re.compile(
    rf"\b(?:{_STYPE_ALT})\b\s*(?:(?::|=|\()\s*(\d{{1,4}})\s*(?:nos?\.?|numbers?)?\)?|-\s*(\d{{1,4}})\s+(?:nos?\.?|numbers?)\b)",
    re.IGNORECASE,
)
_CHAINAGE_RANGE_RE = re.compile(
    r"(?:(?:from|between)\s+)?((?:ch(?:ainage)?\.?|km\.?)\s*[:\-]?\s*\d{1,4}(?:\s*\+\s*\d{1,3}(?:\.\d+)?|\.\d+)?\s*(?:m(?:tr)?|km)?|\b\d{1,4}\s*\+\s*\d{3}(?:\.\d+)?\s*(?:m(?:tr)?|km)?)"
    r"\s+(?:to|and|-|–)\s+"
    r"((?:ch(?:ainage)?\.?|km\.?)\s*[:\-]?\s*\d{1,4}(?:\s*\+\s*\d{1,3}(?:\.\d+)?|\.\d+)?\s*(?:m(?:tr)?|km)?|\b\d{1,4}\s*\+\s*\d{3}(?:\.\d+)?\s*(?:m(?:tr)?|km)?)",
    re.IGNORECASE,
)

_EDITION_YEAR_RE = re.compile(
    r"(?:\b(?:edition|revised|revision|published|reprint|year)\b[^\n\d]{0,20}(19\d{2}|20\d{2})\b)"
    r"|(?:\b((?:First|Second|Third|Fourth|Fifth|Sixth|1st|2nd|3rd|4th|5th|6th)\s+Revision(?:\s*\(?(?:19\d{2}|20\d{2})\)?)?)\b)"
    r"|(?:\b(?:19\d{2}|20[0-3]\d)\b)",
    re.IGNORECASE,
)

_TABLE_HEADING_RE = re.compile(
    r"^(TABLE\s+\d+(?:[.\-]\d+)*(?:[A-Z])?)\s*(?:[:.\-–—]\s*(.+)|\s+(.+))$",
    re.IGNORECASE,
)

_CLAUSE_HEADING_RE = re.compile(
    r"^(?:(?:Clause|Section|Cl\.?|Sec\.?)\s+)?(\d+(?:\.\d+){1,4})\s*[:.\-–—]?\s+([A-Za-z][^\n]{2,140})$",
    re.IGNORECASE,
)

_CLAUSE_SINGLE_RE = re.compile(
    r"^(?:Clause|Section|Cl\.?|Sec\.?)\s+(\d+(?:\.\d+){0,4})\s*[:.\-–—]?\s+([A-Za-z][^\n]{2,140})$",
    re.IGNORECASE,
)

_CHAPTER_HEADING_RE = re.compile(
    r"^(CHAPTER\s*[-–:]?\s*(?:\d+|[IVXLCDM]+))\s*[:.\-–—]?\s*(.*)$",
    re.IGNORECASE,
)

_DPR_NUM_SECTION_RE = re.compile(
    r"^(\d{1,2}(?:\.\d{1,2}){0,2})\.?\s+([A-Z][A-Za-z0-9 &/,()\-–]{2,100})$"
)

_STANDALONE_SECTIONS = {
    "EXECUTIVE SUMMARY",
    "SALIENT FEATURES",
    "INTRODUCTION",
    "PROJECT DESCRIPTION",
    "TRAFFIC SURVEY AND FORECAST",
    "TRAFFIC STUDIES",
    "ENGINEERING SURVEYS AND INVESTIGATIONS",
    "ALIGNMENT AND GEOMETRIC DESIGN",
    "GEOMETRIC DESIGN",
    "PAVEMENT DESIGN",
    "DESIGN OF STRUCTURES",
    "CROSS DRAINAGE STRUCTURES",
    "DRAINAGE AND PROTECTION WORKS",
    "ROAD SAFETY AND TRAFFIC MANAGEMENT",
    "ENVIRONMENTAL AND SOCIAL IMPACT",
    "COST ESTIMATE",
    "ECONOMIC AND FINANCIAL ANALYSIS",
    "CONCLUSIONS AND RECOMMENDATIONS",
}

_DESIGN_PARAM_PATTERNS: list[tuple[str, re.Pattern[str], str | None]] = [
    (
        "design_speed",
        re.compile(r"\bdesign\s+speed\s*[:=\-]?\s*(\d+(?:\.\d+)?)\s*(kmph|km/h|kph)\b", re.IGNORECASE),
        "kmph",
    ),
    (
        "carriageway_width",
        re.compile(r"\b(?:carriageway|carriage\s+way)\s+width\s*[:=\-]?\s*(\d+(?:\.\d+)?)\s*(m|mtr|metres?|meters?)\b", re.IGNORECASE),
        "m",
    ),
    (
        "row_width",
        re.compile(r"\b(?:right\s+of\s+way|row|prow)\s*[:=\-]?\s*(\d+(?:\.\d+)?)\s*(m|mtr|metres?|meters?)\b", re.IGNORECASE),
        "m",
    ),
    (
        "design_cbr",
        re.compile(r"\b(?:design\s+)?cbr\s*[:=\-]?\s*(\d+(?:\.\d+)?)\s*%", re.IGNORECASE),
        "%",
    ),
    (
        "design_life",
        re.compile(r"\bdesign\s+life\s*[:=\-]?\s*(\d+(?:\.\d+)?)\s*(years?|yrs?)\b", re.IGNORECASE),
        "years",
    ),
    (
        "design_traffic_msa",
        re.compile(r"\b(?:design\s+traffic|cumulative\s+standard\s+axles|msa)\s*[:=\-]?\s*(\d+(?:\.\d+)?)\s*msa\b", re.IGNORECASE),
        "MSA",
    ),
]


def format_chainage(metres: int) -> str:
    return f"KM {metres // 1000}+{metres % 1000:03d}"


def extract_chainages_with_offsets(text: str) -> list[tuple[int, str, int, int]]:
    """Find all chainages in free text and return (metres, raw_substring, start, end)."""
    if not text:
        return []
    results: list[tuple[int, str, int, int]] = []
    for match in _CHAINAGE_SPAN_RE.finditer(text):
        raw = match.group(0).strip()
        val = parse_chainage(raw)
        if val is not None and 0 <= val <= 5_000_000:
            results.append((val, raw, match.start(), match.end()))
    return results


def extract_chainages_from_text(text: str) -> list[tuple[int, str]]:
    """Find all chainages in free text and return (metres, raw_substring)."""
    return [(val, raw) for val, raw, _, _ in extract_chainages_with_offsets(text)]


def is_title_block_text(text: str) -> bool:
    """Return True if text looks like a drawing title block or consultant address block."""
    if not text:
        return False
    return bool(_TITLE_BLOCK_RE.search(text))


def has_structure_context(text: str, extra_context: str = "") -> bool:
    """Return True if text (or beside text) mentions structure/bridge/culvert or a chainage."""
    combined = f"{text} {extra_context}".strip()
    if not combined:
        return False
    return bool(_STRUCTURE_CONTEXT_KW_RE.search(combined) or extract_chainages_from_text(combined))


def extract_structure_ids_with_offsets(
    text: str,
    *,
    require_context: bool = True,
    context_text: str = "",
) -> list[tuple[str, int, int]]:
    """Find candidate highway structure IDs with character offsets, preserving order."""
    if not text or is_title_block_text(text):
        return []
    if require_context and not has_structure_context(text, context_text):
        return []
    out: list[tuple[str, int, int]] = []
    for match in _STRUCTURE_ID_RE.finditer(text):
        raw = re.sub(r"\s+", "-", match.group(1).strip().upper())
        if raw.startswith(("IS-", "NH-", "SH-", "IRC-")):
            continue
        prefix_win = text[max(0, match.start() - 32) : match.start()]
        if _NON_STRUCTURE_PREFIX_RE.search(prefix_win):
            continue
        out.append((raw, match.start(), match.end()))
    return out


def extract_structure_ids(
    text: str,
    *,
    require_context: bool = True,
    context_text: str = "",
) -> list[str]:
    """Find candidate highway structure IDs in text, preserving order and deduplicating."""
    seen: set[str] = set()
    out: list[str] = []
    for raw, _, _ in extract_structure_ids_with_offsets(
        text,
        require_context=require_context,
        context_text=context_text,
    ):
        if raw not in seen:
            seen.add(raw)
            out.append(raw)
    return out


def parse_span(s: str, *, allow_bare: bool = True) -> dict[str, Any] | None:
    """Parse span notation like '3 x 25 m' or '4 x 20m + 2 x 15m' or '30 m'."""
    if not s or not isinstance(s, str):
        return None
    text = s.strip()
    if not text or text in {"-", "--", "NA", "N/A", "nil", "Nil"}:
        return None

    # Ignore pure 3-factor dimension strings like 2 x 4.0 x 3.0
    if re.search(r"\d+\s*[xX×]\s*\d+(?:\.\d+)?\s*[xX×]\s*\d+", text):
        return None

    parts: list[dict[str, float | int]] = []
    total_count = 0
    total_span = 0.0

    segments = re.split(r"\s*[+,&]\s*", text)
    for seg in segments:
        seg = seg.strip()
        if not seg:
            continue
        m_mult = _SPAN_MULT_RE.search(seg)
        if m_mult:
            cnt = int(m_mult.group(1))
            val = float(m_mult.group(2))
            unit_raw = (m_mult.group(3) or "m").lower()
            if unit_raw == "mm":
                val = val / 1000.0
            parts.append({"count": cnt, "each_m": round(val, 4)})
            total_count += cnt
            total_span += cnt * val
            continue

        m_unit = _SPAN_SINGLE_UNIT_RE.search(seg)
        if m_unit and allow_bare:
            val = float(m_unit.group(1))
            parts.append({"count": 1, "each_m": round(val, 4)})
            total_count += 1
            total_span += val
            continue

        if allow_bare and _SPAN_BARE_NUM_RE.fullmatch(seg):
            val = float(seg)
            parts.append({"count": 1, "each_m": round(val, 4)})
            total_count += 1
            total_span += val

    if not parts or total_span <= 0:
        return None

    each_m = parts[0]["each_m"] if len(parts) == 1 else None
    return {
        "raw": text,
        "count": total_count,
        "each_m": each_m,
        "total_span_m": round(total_span, 4),
        "parts": parts,
    }


def parse_dimensions(s: str) -> dict[str, Any] | None:
    """Parse culvert/structure dimensions such as '2 x 4.0 x 3.0 m' or '1200 mm dia'."""
    if not s or not isinstance(s, str):
        return None
    text = s.strip()
    if not text or text in {"-", "--", "NA", "N/A", "nil", "Nil"}:
        return None

    dia = _DIA_RE.search(text)
    if dia:
        val_str = dia.group(1) or dia.group(3)
        unit_str = (dia.group(2) or dia.group(4) or "mm").lower()
        val = float(val_str)
        dia_mm = val * 1000.0 if unit_str == "m" else (val * 10.0 if unit_str == "cm" else val)
        return {
            "raw": text,
            "diameter_mm": round(dia_mm, 2),
            "unit": "mm",
        }

    cell = _CELL_DIM_RE.search(text)
    if cell:
        cells = int(cell.group(1)) if cell.group(1) else None
        d1 = float(cell.group(2))
        u1 = normalize_unit(cell.group(3) or "") if cell.group(3) else None
        d2 = float(cell.group(4))
        u2 = normalize_unit(cell.group(5) or "") if cell.group(5) else None
        d3 = float(cell.group(6)) if cell.group(6) else None
        u3 = normalize_unit(cell.group(7) or "") if cell.group(7) else None

        unit = u3 or u2 or u1 or "m"
        if d3 is not None and cells is None and d1.is_integer() and d1 <= 10:
            # e.g. "2 x 4.0 x 3.0 m" -> 2 cells of 4.0m x 3.0m
            return {
                "raw": text,
                "cells": int(d1),
                "width_m": d2,
                "height_m": d3,
                "unit": unit,
            }
        out: dict[str, Any] = {
            "raw": text,
            "width_m": d1,
            "height_m": d2,
            "unit": unit,
        }
        if cells is not None:
            out["cells"] = cells
        if d3 is not None:
            out["length_m"] = d3
        return out

    return None


def canonicalize_standard_code(raw: str) -> str:
    """Normalize IRC / MoRTH / IS standard names into canonical form (e.g. 'IRC:SP:84')."""
    s = re.sub(r"\s+", " ", raw.strip())
    if re.match(r"^morth\b", s, re.IGNORECASE):
        return "MoRTH"
    m_sp = re.match(r"^irc\s*[:\-]?\s*sp\s*[:\-]?\s*(\d+)", s, re.IGNORECASE)
    if m_sp:
        return f"IRC:SP:{m_sp.group(1)}"
    m_irc = re.match(r"^irc\s*[:\-]?\s*(\d+)", s, re.IGNORECASE)
    if m_irc:
        return f"IRC:{m_irc.group(1)}"
    m_is = re.match(r"^IS\s*[:\-]?\s*(\d+)", s)
    if m_is:
        return f"IS:{m_is.group(1)}"
    return re.sub(r"\s+", "", s).upper()


def extract_reference_meta(pages_text: list[str], filename: str) -> dict[str, str]:
    """Read code and edition from title pages (1-2), falling back to filename."""
    title_blob = "\n".join(pages_text[:2]) if pages_text else ""
    code = ""
    edition = ""

    code_match = _REF_CODE_RE.search(title_blob) or _REF_CODE_RE.search(filename)
    if code_match:
        matched = code_match.group(1)
        yr_split = re.search(r"[–\-]\s*((?:19|20)\d{2})\s*$", matched)
        if yr_split:
            edition = yr_split.group(1)
            matched = matched[: yr_split.start()]
        code = canonicalize_standard_code(matched)

    if not edition:
        ed_match = _EDITION_YEAR_RE.search(title_blob) or _EDITION_YEAR_RE.search(filename)
        if ed_match:
            edition = (ed_match.group(1) or ed_match.group(2) or ed_match.group(0)).strip()

    if not code:
        code = filename.rsplit(".", 1)[0]

    return {"code": code, "edition": edition}


def extract_clause_citations_from_text(text: str) -> list[dict[str, str]]:
    """Extract standard/code citations (IRC, MoRTH, IS) and optional edition/clause from prose."""
    if not text:
        return []
    out: list[dict[str, str]] = []
    seen: set[tuple[str, str, str]] = set()
    for m in _PROSE_CITATION_RE.finditer(text):
        raw = m.group(1).strip()
        code = canonicalize_standard_code(raw)
        yr_m = re.search(r"\b(19\d{2}|20[0-3]\d)\b", raw)
        edition = yr_m.group(1) if yr_m else ""
        if not edition:
            tail_win = text[m.end() : m.end() + 25]
            ed_tail = re.match(r"^\s*[,(\s]*(?:edition|ed\.?)?\s*\(?\s*(19\d{2}|20[0-3]\d)\b", tail_win, re.IGNORECASE)
            if ed_tail:
                edition = ed_tail.group(1)

        clause = "General"
        prefix_win = text[max(0, m.start() - 40) : m.start()]
        lead_m = _LEADING_CLAUSE_RE.search(prefix_win)
        if lead_m:
            clause = lead_m.group(1)
        else:
            trail_win = text[m.end() : m.end() + 35]
            trail_m = _TRAILING_CLAUSE_RE.match(trail_win)
            if trail_m:
                clause = trail_m.group(1)

        dedup_key = (code, edition, clause)
        if dedup_key not in seen:
            seen.add(dedup_key)
            out.append({"code": code, "edition": edition, "clause": clause, "raw": raw})
    return out


def _spans_overlap(a_start: int, a_end: int, ranges: list[tuple[int, int]]) -> bool:
    return any(not (a_end <= rs or a_start >= re_) for rs, re_ in ranges)


def extract_spans_and_dimensions_from_text(
    text: str,
) -> tuple[list[tuple[dict[str, Any], int, int]], list[tuple[dict[str, Any], int, int]]]:
    """Extract (span_dicts_with_offsets, dim_dicts_with_offsets) from prose without overlap."""
    if not text:
        return [], []

    dims: list[tuple[dict[str, Any], int, int]] = []
    used_ranges: list[tuple[int, int]] = []

    # 1. 3D dimensions (e.g. '2 x 4.0 x 3.0 m')
    for m in _DIM_3D_RE.finditer(text):
        parsed = parse_dimensions(m.group(0))
        if parsed is not None:
            dims.append((parsed, m.start(), m.end()))
            used_ranges.append((m.start(), m.end()))

    # 2. Diameter dimensions (e.g. '1200 mm dia')
    for m in _DIA_RE.finditer(text):
        if _spans_overlap(m.start(), m.end(), used_ranges):
            continue
        parsed = parse_dimensions(m.group(0))
        if parsed is not None:
            dims.append((parsed, m.start(), m.end()))
            used_ranges.append((m.start(), m.end()))

    # 3. Explicit 2D vent/opening/decimal dimensions (e.g. '4.0 x 3.0 m vent', 'opening 12.0 x 5.5 m')
    for m in _DIM_2D_EXPLICIT_RE.finditer(text):
        if _spans_overlap(m.start(), m.end(), used_ranges):
            continue
        parsed = parse_dimensions(m.group(0))
        if parsed is not None:
            dims.append((parsed, m.start(), m.end()))
            used_ranges.append((m.start(), m.end()))

    spans: list[tuple[dict[str, Any], int, int]] = []
    # 4. Multi-span expressions (e.g. '3 x 25 m', '4 x 20m + 2 x 15m')
    for m in _SPAN_PROSE_MULT_RE.finditer(text):
        if _spans_overlap(m.start(), m.end(), used_ranges):
            continue
        parsed = parse_span(m.group(0), allow_bare=False)
        if parsed is not None:
            spans.append((parsed, m.start(), m.end()))
            used_ranges.append((m.start(), m.end()))

    # 5. Prose word span expressions (e.g. '2 spans of 15 m', 'clear span of 30 m')
    for m in _SPAN_PROSE_WORDS_RE.finditer(text):
        if _spans_overlap(m.start(), m.end(), used_ranges):
            continue
        if m.group(1) and m.group(2):
            cnt = int(m.group(1))
            val = float(m.group(2))
            parsed = {
                "raw": m.group(0).strip(),
                "count": cnt,
                "each_m": round(val, 4),
                "total_span_m": round(cnt * val, 4),
                "parts": [{"count": cnt, "each_m": round(val, 4)}],
            }
        elif m.group(4):
            val = float(m.group(4))
            parsed = {
                "raw": m.group(0).strip(),
                "count": 1,
                "each_m": round(val, 4),
                "total_span_m": round(val, 4),
                "parts": [{"count": 1, "each_m": round(val, 4)}],
            }
        else:
            parsed = None
        if parsed is not None and parsed["total_span_m"] > 0:
            spans.append((parsed, m.start(), m.end()))
            used_ranges.append((m.start(), m.end()))

    return spans, dims


def extract_chainage_ranges_from_text(text: str) -> list[tuple[int, int, str]]:
    """Extract explicit chainage ranges like 'from Ch. 0+000 to KM 12+450'."""
    if not text:
        return []
    out: list[tuple[int, int, str]] = []
    for m in _CHAINAGE_RANGE_RE.finditer(text):
        s_m = parse_chainage(m.group(1).strip())
        e_m = parse_chainage(m.group(2).strip())
        if s_m is not None and e_m is not None and 0 <= s_m <= 5_000_000 and 0 <= e_m <= 5_000_000:
            lo, hi = (s_m, e_m) if s_m <= e_m else (e_m, s_m)
            out.append((lo, hi, m.group(0).strip()))
    return out


def extract_structure_counts_from_text(text: str) -> list[dict[str, Any]]:
    """Extract narrative structure counts like '12 Hume Pipe Culverts' or '4 Minor Bridges'."""
    if not text:
        return []
    out: list[dict[str, Any]] = []
    used: list[tuple[int, int]] = [
        (s, e) for _, s, e in extract_structure_ids_with_offsets(text, require_context=False)
    ]

    def _matched_stype(match: re.Match[str]) -> str | None:
        for i, (_, canonical) in enumerate(_STRUCTURE_TYPE_SPECS):
            if match.group(f"st{i}") is not None:
                return canonical
        return None

    for regex, is_before in ((_STYPE_BEFORE_RE, True), (_STYPE_AFTER_RE, False)):
        for m in regex.finditer(text):
            if _spans_overlap(m.start(), m.end(), used):
                continue
            stype = _matched_stype(m)
            if not stype:
                continue
            if is_before:
                num_str = m.group(1)
            else:
                num_str = next((g for g in m.groups()[-2:] if g is not None), None)
            if not num_str:
                continue
            cnt = int(num_str)
            if cnt <= 0:
                continue
            used.append((m.start(), m.end()))
            out.append(
                {
                    "structure_type": stype,
                    "count": cnt,
                    "raw": m.group(0).strip(),
                    "start": m.start(),
                    "end": m.end(),
                }
            )
    return out


def extract_clause_or_table_heading(line: str) -> tuple[str, str, str] | None:
    """Return ('table'|'clause', key, heading) for reference doc headings, else None."""
    text = re.sub(r"\s+", " ", line.strip())
    if not text or len(text) < 5 or len(text) > 180:
        return None

    tm = _TABLE_HEADING_RE.match(text)
    if tm:
        t_key = re.sub(r"\s+", " ", tm.group(1).title())
        t_head = (tm.group(2) or tm.group(3) or "").strip(" :-–—.")
        if t_head and not re.fullmatch(r"[\d.\s]+", t_head):
            return ("table", t_key, t_head)

    cm = _CLAUSE_SINGLE_RE.match(text) or _CLAUSE_HEADING_RE.match(text)
    if cm:
        num = cm.group(1).strip()
        head = cm.group(2).strip(" :-–—")
        # Filter out dates or numeric lines or trailing page numbers
        head = re.sub(r"\s+\.{2,}\s*\d+\s*$", "", head).strip()
        if not head or len(head) < 3:
            return None
        # Skip obvious prose sentences (ending with period and very long) or years like 2019
        first_part = int(num.split(".")[0])
        if first_part > 100:
            return None
        if head.endswith(".") and len(head.split()) > 12:
            return None
        return ("clause", num, head)

    return None


def extract_dpr_section_heading(line: str) -> tuple[str, str, int] | None:
    """Return (section_key, heading_title, level) for DPR chapter/section headings."""
    text = re.sub(r"\s+", " ", line.strip())
    if not text or len(text) < 4 or len(text) > 140:
        return None

    # Strip TOC dot-leaders and page numbers if any
    text_no_toc = re.sub(r"\s*\.{3,}\s*\d+\s*$", "", text).strip()

    ch = _CHAPTER_HEADING_RE.match(text_no_toc)
    if ch:
        key = re.sub(r"\s+", " ", ch.group(1).title())
        title = ch.group(2).strip(" :-–—") or key
        return (key, title, 1)

    ns = _DPR_NUM_SECTION_RE.match(text_no_toc)
    if ns:
        num = ns.group(1)
        title = ns.group(2).strip(" :-–—")
        if int(num.split(".")[0]) <= 30 and len(title) >= 3:
            level = num.count(".") + 1
            return (num, title, level)

    upper = text_no_toc.upper().strip(" :-–—")
    if upper in _STANDALONE_SECTIONS:
        return (upper.title(), text_no_toc, 1)

    return None


def extract_design_params(text: str) -> list[tuple[str, float | str, str | None, str]]:
    """Return list of (param_key, value, unit, raw_match)."""
    if not text:
        return []
    out: list[tuple[str, float | str, str | None, str]] = []
    for key, regex, unit in _DESIGN_PARAM_PATTERNS:
        for m in regex.finditer(text):
            val = parse_indian_number(m.group(1))
            if val is not None:
                out.append((key, val, unit, m.group(0).strip()))
    return out
