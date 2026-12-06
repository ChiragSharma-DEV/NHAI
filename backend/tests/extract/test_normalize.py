from __future__ import annotations

import pytest

from pipeline.normalize import normalize_unit, parse_chainage, parse_indian_number


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("KM 12+450", 12450),
        ("km 12 + 450", 12450),
        ("Ch. 0+000", 0),
        ("Chainage 12+050", 12050),
        ("12+450", 12450),
        ("12+450m", 12450),
        ("Km 12.450", 12450),
        ("12.45 km", 12450),
        ("KM 12", 12000),
        ("Ch 450 m", 450),
        ("", None),
        ("   ", None),
        ("100 kmph", None),
        ("12345", None),
        ("not a chainage", None),
    ],
)
def test_parse_chainage(raw: str, expected: int | None) -> None:
    assert parse_chainage(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("2,00,000", 200000.0),
        ("12,34,567.89", 1234567.89),
        ("1.5 Cr", 15000000.0),
        ("2.5 Lakhs", 250000.0),
        ("3 Lac", 300000.0),
        ("Rs. 1,50,000/-", 150000.0),
        ("₹ 75,000", 75000.0),
        ("(50,000)", -50000.0),
        ("500 K", 500000.0),
        ("1.2 Mn", 1200000.0),
        ("1,000,000", 1000000.0),
        ("", None),
        ("1,23", None),
        ("abc", None),
    ],
)
def test_parse_indian_number(raw: str, expected: float | None) -> None:
    assert parse_indian_number(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("cu.m", "cum"),
        ("Cu. M.", "cum"),
        ("m³", "cum"),
        ("sq.m", "sqm"),
        ("m2", "sqm"),
        ("Rmt", "rm"),
        ("Running Metre", "rm"),
        ("M.T.", "mt"),
        ("Tonnes", "mt"),
        ("Nos.", "nos"),
        ("L.S.", "ls"),
        ("Hectare", "ha"),
        ("kmph", "kmph"),
        ("", None),
        ("unknown_xyz", None),
    ],
)
def test_normalize_unit(raw: str, expected: str | None) -> None:
    assert normalize_unit(raw) == expected
