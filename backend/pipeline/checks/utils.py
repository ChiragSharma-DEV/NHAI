from __future__ import annotations

import re
from typing import Any, Literal

from app.schemas import Evidence, Fact, ObservationContext

_CHAINAGE_PLUS_RE = re.compile(r"(?:KM\s*)?(\d+)\s*\+\s*(\d+(?:\.\d+)?)", re.IGNORECASE)
_CHAINAGE_KM_RE = re.compile(r"^(\d+(?:\.\d+)?)\s*km$", re.IGNORECASE)
_CHAINAGE_M_RE = re.compile(r"^(\d+(?:\.\d+)?)\s*m$", re.IGNORECASE)
_SPAN_MULTI_RE = re.compile(r"^\s*(\d+)\s*[xX×]\s*(\d+(?:\.\d+)?)\s*(mm|cm|m|km)?\s*$")
_YEAR_RE = re.compile(r"\b(19\d{2}|20\d{2})\b")

_LENGTH_TO_M = {
    "mm": 0.001,
    "cm": 0.01,
    "m": 1.0,
    "km": 1000.0,
}

_UNIT_ALIASES = {
    "m": "m",
    "meter": "m",
    "meters": "m",
    "metre": "m",
    "metres": "m",
    "mm": "mm",
    "millimeter": "mm",
    "millimeters": "mm",
    "millimetre": "mm",
    "millimetres": "mm",
    "cm": "cm",
    "centimeter": "cm",
    "centimetre": "cm",
    "km": "km",
    "kilometer": "km",
    "kilometre": "km",
    "kmph": "kmph",
    "km/h": "kmph",
    "km/hr": "kmph",
    "%": "percent",
    "percent": "percent",
    "pct": "percent",
    "nos": "nos",
    "no": "nos",
    "no.": "nos",
    "number": "nos",
    "numbers": "nos",
    "unit": "nos",
    "units": "nos",
    "inr": "INR",
    "rs": "INR",
    "rs.": "INR",
    "rupee": "INR",
    "rupees": "INR",
    "₹": "INR",
    "cum": "cum",
    "cu.m": "cum",
    "m3": "cum",
    "m^3": "cum",
    "sqm": "sqm",
    "sq.m": "sqm",
    "m2": "sqm",
    "m^2": "sqm",
}


def normalize_unit_str(unit: str | None) -> str | None:
    if unit is None:
        return None
    cleaned = " ".join(unit.strip().lower().split())
    if not cleaned:
        return None
    return _UNIT_ALIASES.get(cleaned, unit.strip())


def parse_number(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val)
    if not isinstance(val, str):
        return None

    s = val.strip()
    if not s:
        return None
    # Strip currency prefixes/symbols
    s = re.sub(r"^(?:rs\.?|inr|₹)\s*", "", s, flags=re.IGNORECASE).strip()

    mult = 1.0
    if re.search(r"\b(?:cr|crore|crores)\b", s, flags=re.IGNORECASE):
        mult = 1e7
        s = re.sub(r"\b(?:cr|crore|crores)\b", "", s, flags=re.IGNORECASE).strip()
    elif re.search(r"\b(?:lakh|lakhs|lac|lacs)\b", s, flags=re.IGNORECASE):
        mult = 1e5
        s = re.sub(r"\b(?:lakh|lakhs|lac|lacs)\b", "", s, flags=re.IGNORECASE).strip()

    s = s.replace(",", "").strip()
    try:
        return float(s) * mult
    except ValueError:
        return None


def parse_chainage_m(val: Any, unit: str | None = None) -> int | None:
    if val is None or isinstance(val, bool):
        return None
    norm_u = normalize_unit_str(unit)
    if isinstance(val, (int, float)):
        if norm_u == "km":
            return int(round(float(val) * 1000.0))
        return int(round(float(val)))
    if not isinstance(val, str):
        return None

    s = val.strip()
    if not s:
        return None
    m = _CHAINAGE_PLUS_RE.search(s)
    if m:
        km_part = int(m.group(1))
        m_part = float(m.group(2))
        return km_part * 1000 + int(round(m_part))
    m_km = _CHAINAGE_KM_RE.match(s)
    if m_km:
        return int(round(float(m_km.group(1)) * 1000.0))
    m_m = _CHAINAGE_M_RE.match(s)
    if m_m:
        return int(round(float(m_m.group(1))))
    num = parse_number(s)
    if num is not None:
        if norm_u == "km":
            return int(round(num * 1000.0))
        return int(round(num))
    return None


def format_chainage(meters: int) -> str:
    sign = "-" if meters < 0 else ""
    abs_m = abs(meters)
    return f"{sign}{abs_m // 1000}+{abs_m % 1000:03d}"


def convert_to_unit(
    value: float,
    from_unit: str | None,
    target_unit: str | None,
) -> float | None:
    fu = normalize_unit_str(from_unit)
    tu = normalize_unit_str(target_unit)
    if fu is None or tu is None or fu == tu:
        return value
    if fu in _LENGTH_TO_M and tu in _LENGTH_TO_M:
        return value * _LENGTH_TO_M[fu] / _LENGTH_TO_M[tu]
    return None


def parse_span_or_dim(value: Any, unit: str | None) -> tuple[str, Any, str]:
    """Return (representation_kind, canonical_comparable, display_string)."""
    norm_u = normalize_unit_str(unit)
    if isinstance(value, str):
        m = _SPAN_MULTI_RE.match(value)
        if m:
            count = int(m.group(1))
            length = float(m.group(2))
            u = normalize_unit_str(m.group(3)) or norm_u or "m"
            length_m = convert_to_unit(length, u, "m")
            if length_m is not None:
                return ("multi_span", (count, round(length_m, 6)), value.strip())
            return ("multi_span_raw", (count, round(length, 6), u), value.strip())

    num = parse_number(value)
    if num is not None:
        if norm_u in _LENGTH_TO_M:
            val_m = convert_to_unit(num, norm_u, "m")
            assert val_m is not None
            disp = f"{value} {unit}".strip() if unit else str(value)
            return ("length_m", round(val_m, 6), disp)
        disp = f"{value} {unit}".strip() if unit else str(value)
        return ("numeric", (round(num, 6), norm_u or ""), disp)

    text = " ".join(str(value or "").strip().lower().split())
    disp = f"{value} {unit}".strip() if unit else str(value)
    return ("text", text, disp)


def dedup_eids(eids: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for eid in eids:
        if eid and eid not in seen:
            seen.add(eid)
            out.append(eid)
    return out


def format_location(ev_ids: list[str], evidence_by_id: dict[str, Evidence]) -> str:
    for eid in ev_ids:
        ev = evidence_by_id.get(eid)
        if ev is not None:
            chapter = ev.attrs.get("chapter") or ev.attrs.get("section")
            if chapter:
                return f"{chapter}, p. {ev.page}"
            return f"p. {ev.page}"
    return "page unknown"


def compute_confidence(
    ev_ids: list[str],
    evidence_by_id: dict[str, Evidence],
) -> Literal["high", "medium", "low"]:
    evs = [evidence_by_id[eid] for eid in ev_ids if eid in evidence_by_id]
    if not evs:
        return "low"
    if any(ev.source == "ocr" for ev in evs):
        return "medium"
    return "high"


def extract_context(
    facts: list[Fact],
    structure_id: str | None = None,
) -> ObservationContext:
    sid = structure_id
    stype: str | None = None
    road_cat: str | None = None
    terrain: str | None = None

    for f in facts:
        if sid is None and f.attrs.get("structure_id"):
            sid = str(f.attrs["structure_id"])
        if stype is None and f.attrs.get("structure_type"):
            stype = str(f.attrs["structure_type"])
        if road_cat is None and f.attrs.get("road_category"):
            road_cat = str(f.attrs["road_category"])
        if terrain is None and f.attrs.get("terrain"):
            terrain = str(f.attrs["terrain"])

    return ObservationContext(
        structure_id=sid,
        structure_type=stype,
        road_category=road_cat,
        terrain=terrain,
    )


def extract_edition_year(edition: str | None) -> int | None:
    if not edition:
        return None
    years = _YEAR_RE.findall(str(edition))
    if not years:
        return None
    return max(int(y) for y in years)


def normalize_code_name(code: str) -> str:
    return re.sub(r"[\s\-_]+", "", code.strip().upper())


def normalize_section_name(name: str) -> str:
    cleaned = re.sub(r"^(?:chapter|section|sec\.?|annexure)\s*[\d.]*\s*[:\-–.]?\s*", "", name.strip(), flags=re.IGNORECASE)
    cleaned = re.sub(r"^[\d.]+\s+", "", cleaned)
    cleaned = re.sub(r"[^a-z0-9]+", " ", cleaned.lower()).strip()
    return cleaned
