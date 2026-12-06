from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

_CHAINAGE_PLUS_RE = re.compile(
    r"^(?:(?:ch(?:ainage)?\.?|km\.?|at|@)\s*[:\-]?\s*)?"
    r"(\d{1,4})\s*\+\s*(\d{1,3}(?:\.\d+)?)\s*(?:m(?:tr|eters?|etres?)?|km)?$",
    re.IGNORECASE,
)

_CHAINAGE_KM_RE = re.compile(
    r"^(?:(?:ch(?:ainage)?\.?\s*[:\-]?\s*)?(?:km\.?\s*[:\-]?\s*(\d{1,4}(?:\.\d+)?))|"
    r"(?:ch(?:ainage)?\.?\s*[:\-]?\s*)?(\d{1,4}(?:\.\d+)?)\s*km\.?)$",
    re.IGNORECASE,
)

_CHAINAGE_M_RE = re.compile(
    r"^(?:ch(?:ainage)?\.?\s*[:\-]?\s*)(\d{1,7}(?:\.\d+)?)\s*(?:m|mtrs?|meters?|metres?)?$",
    re.IGNORECASE,
)

_MULTIPLIERS: dict[str, Decimal] = {
    "cr": Decimal("10000000"),
    "crore": Decimal("10000000"),
    "crores": Decimal("10000000"),
    "lac": Decimal("100000"),
    "lacs": Decimal("100000"),
    "lakh": Decimal("100000"),
    "lakhs": Decimal("100000"),
    "k": Decimal("1000"),
    "thousand": Decimal("1000"),
    "thousands": Decimal("1000"),
    "mn": Decimal("1000000"),
    "mio": Decimal("1000000"),
    "million": Decimal("1000000"),
    "millions": Decimal("1000000"),
    "bn": Decimal("1000000000"),
    "billion": Decimal("1000000000"),
    "billions": Decimal("1000000000"),
}

_INDIAN_NUM_RE = re.compile(
    r"^(?:(?:rs\.?|inr|₹)\s*)?"
    r"([+-]?(?:\d{1,2}(?:,\d{2})*,\d{3}|\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?|\.\d+)"
    r"(?:\s*(cr(?:ores?)?|lacs?|lakhs?|k|thousands?|mn|mio|millions?|bn|billions?)\.?)?"
    r"(?:\s*/-)?$",
    re.IGNORECASE,
)

_PAREN_NEG_RE = re.compile(r"^\((.+)\)$")

_UNIT_MAP: dict[str, str] = {
    # Volume
    "cum": "cum",
    "cu.m": "cum",
    "cu m": "cum",
    "cu. m": "cum",
    "cu.mtr": "cum",
    "cu.mtrs": "cum",
    "cu mtr": "cum",
    "cu mtrs": "cum",
    "cbm": "cum",
    "m3": "cum",
    "m^3": "cum",
    "m³": "cum",
    "cubic meter": "cum",
    "cubic metre": "cum",
    "cubic meters": "cum",
    "cubic metres": "cum",
    # Area
    "sqm": "sqm",
    "sq.m": "sqm",
    "sq m": "sqm",
    "sq. m": "sqm",
    "sq.mtr": "sqm",
    "sq.mtrs": "sqm",
    "sq mtr": "sqm",
    "sq mtrs": "sqm",
    "m2": "sqm",
    "m^2": "sqm",
    "m²": "sqm",
    "square meter": "sqm",
    "square metre": "sqm",
    "square meters": "sqm",
    "square metres": "sqm",
    "ha": "ha",
    "hec": "ha",
    "hectare": "ha",
    "hectares": "ha",
    "sqkm": "sqkm",
    "sq.km": "sqkm",
    "sq km": "sqkm",
    "km2": "sqkm",
    "km^2": "sqkm",
    "km²": "sqkm",
    # Length
    "rm": "rm",
    "r.m": "rm",
    "rmt": "rm",
    "r.mt": "rm",
    "lm": "rm",
    "l.m": "rm",
    "running meter": "rm",
    "running metre": "rm",
    "running meters": "rm",
    "running metres": "rm",
    "m": "m",
    "mtr": "m",
    "mtrs": "m",
    "meter": "m",
    "metre": "m",
    "meters": "m",
    "metres": "m",
    "km": "km",
    "kms": "km",
    "kilometer": "km",
    "kilometre": "km",
    "kilometers": "km",
    "kilometres": "km",
    "mm": "mm",
    "millimeter": "mm",
    "millimetre": "mm",
    "millimeters": "mm",
    "millimetres": "mm",
    "cm": "cm",
    "centimeter": "cm",
    "centimetre": "cm",
    "centimeters": "cm",
    "centimetres": "cm",
    # Weight / Mass
    "mt": "mt",
    "m.t": "mt",
    "t": "mt",
    "ton": "mt",
    "tons": "mt",
    "tonne": "mt",
    "tonnes": "mt",
    "metric ton": "mt",
    "metric tonne": "mt",
    "metric tonnes": "mt",
    "kg": "kg",
    "kgs": "kg",
    "kilogram": "kg",
    "kilograms": "kg",
    "qtl": "qtl",
    "quintal": "qtl",
    "quintals": "qtl",
    # Counts / Lump sum / Misc
    "no": "nos",
    "nos": "nos",
    "number": "nos",
    "numbers": "nos",
    "each": "nos",
    "ea": "nos",
    "pc": "nos",
    "pcs": "nos",
    "unit": "nos",
    "units": "nos",
    "ls": "ls",
    "l.s": "ls",
    "lump sum": "ls",
    "lumpsum": "ls",
    "job": "ls",
    "set": "set",
    "sets": "set",
    "bag": "bag",
    "bags": "bag",
    "ltr": "ltr",
    "ltrs": "ltr",
    "l": "ltr",
    "liter": "ltr",
    "litre": "ltr",
    "liters": "ltr",
    "litres": "ltr",
    "hr": "hr",
    "hrs": "hr",
    "hour": "hr",
    "hours": "hr",
    "day": "day",
    "days": "day",
    "month": "month",
    "months": "month",
    "%": "%",
    "percent": "%",
    "percentage": "%",
    "kmph": "kmph",
    "km/h": "kmph",
    "kph": "kmph",
    "m/s": "m/s",
    "kn": "kN",
    "mpa": "MPa",
}


def parse_chainage(s: str) -> int | None:
    """Parse a highway chainage string into integer metres (e.g. 'KM 12+450' -> 12450)."""
    if not s or not isinstance(s, str):
        return None
    text = s.strip().replace("\u2013", "-").replace("\u2014", "-")
    if not text:
        return None

    m = _CHAINAGE_PLUS_RE.match(text)
    if m:
        km = int(m.group(1))
        metres = float(m.group(2))
        return km * 1000 + round(metres)

    m = _CHAINAGE_KM_RE.match(text)
    if m:
        val_str = m.group(1) or m.group(2)
        if val_str is not None:
            return round(float(val_str) * 1000)

    m = _CHAINAGE_M_RE.match(text)
    if m:
        return round(float(m.group(1)))

    return None


def parse_indian_number(s: str) -> float | None:
    """Parse Indian-formatted numbers and magnitude suffixes into float."""
    if not s or not isinstance(s, str):
        return None
    text = s.strip()
    if not text:
        return None

    negative = False
    paren = _PAREN_NEG_RE.match(text)
    if paren:
        negative = True
        text = paren.group(1).strip()

    m = _INDIAN_NUM_RE.match(text)
    if not m:
        return None

    num_str = m.group(1).replace(",", "")
    suffix = m.group(2).lower() if m.group(2) else None

    try:
        val = Decimal(num_str)
    except InvalidOperation:
        return None

    if suffix:
        mult = _MULTIPLIERS.get(suffix)
        if mult is None:
            return None
        val *= mult

    if negative:
        val = -val

    return float(val)


def normalize_unit(s: str) -> str | None:
    """Normalize engineering/BOQ unit strings to canonical symbols."""
    if not s or not isinstance(s, str):
        return None
    cleaned = re.sub(r"\s+", " ", s.strip()).lower()
    if not cleaned:
        return None

    if cleaned in _UNIT_MAP:
        return _UNIT_MAP[cleaned]

    stripped = cleaned.rstrip(".")
    if stripped in _UNIT_MAP:
        return _UNIT_MAP[stripped]

    compact = re.sub(r"\s*\.\s*", ".", stripped)
    if compact in _UNIT_MAP:
        return _UNIT_MAP[compact]

    return None
