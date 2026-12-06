from __future__ import annotations

from pathlib import Path

import pytest

from app.schemas import Evidence, Fact
from pipeline.checks import run_all
from pipeline.rules import load_rules


def _ev(eid: str, doc_id: str, page: int, doc_kind: str) -> Evidence:
    return Evidence(
        id=eid,
        document_id=doc_id,
        page=page,
        bbox=[0.1, 0.1, 0.9, 0.2],
        raw_text=eid,
        source="text",
        attrs={"doc_kind": doc_kind},
    )


def test_at_least_five_technical_yaml_rules(rules_dir: Path) -> None:
    tech_rules = [r for r in load_rules(rules_dir) if r.category.value == "technical"]
    assert len(tech_rules) >= 5


@pytest.mark.parametrize(
    ("rule_id", "param_key", "unit", "ref_bound_attr", "ref_val", "bad_val", "good_val"),
    [
        ("P3-TECH-CARRIAGEWAY-WIDTH", "carriageway_width", "m", "min_value", 7.0, 6.5, 7.5),
        ("P3-TECH-DESIGN-SPEED", "design_speed", "kmph", "min_value", 100, 80, 100),
        ("P3-TECH-VERTICAL-CLEARANCE", "vertical_clearance", "m", "min_value", 5.5, 4.8, 5.5),
        ("P3-TECH-GRADIENT-MAX", "ruling_gradient", "percent", "max_value", 3.3, 4.5, 2.5),
        ("P3-TECH-SHOULDER-WIDTH", "paved_shoulder_width", "m", "min_value", 1.5, 1.0, 1.5),
        ("P3-TECH-FREEBOARD-MIN", "freeboard", "m", "min_value", 1.5, 0.9, 1.8),
    ],
)
def test_p3_all_technical_rules_positive_and_negative(
    rules_dir: Path,
    rule_id: str,
    param_key: str,
    unit: str,
    ref_bound_attr: str,
    ref_val: float,
    bad_val: float,
    good_val: float,
) -> None:
    evs = {
        "EV-T1": _ev("EV-T1", "DOC-T", 12, "dpr_report"),
        "EV-R1": _ev("EV-R1", "DOC-R", 4, "reference"),
    }
    ref_fact = Fact(
        id="F-REF",
        document_id="DOC-R",
        kind="clause_ref",
        key=param_key,
        value=ref_val,
        unit=unit,
        attrs={
            "doc_kind": "reference",
            "code": "REF:STD",
            "clause": "Table 1",
            "edition": "2023",
            "param_key": param_key,
            ref_bound_attr: ref_val,
        },
        evidence_ids=["EV-R1"],
    )

    # Positive (violation)
    bad_fact = Fact(
        id="F-DPR-BAD",
        document_id="DOC-T",
        kind="design_param",
        key=param_key,
        value=bad_val,
        unit=unit,
        attrs={"doc_kind": "dpr_report", "road_category": "NH"},
        evidence_ids=["EV-T1"],
    )
    res_pos = run_all([ref_fact, bad_fact], evs, rules_dir, "RUN-P3POS")
    obs = [o for o in res_pos.observations if o.rule_id == rule_id]
    assert len(obs) == 1
    assert obs[0].clause_refs[0].verified is True
    assert obs[0].clause_refs[0].code == "REF:STD"
    assert obs[0].expected and obs[0].expected.value == ref_val
    assert obs[0].found and obs[0].found.value == bad_val

    # Negative (compliant)
    good_fact = Fact(
        id="F-DPR-GOOD",
        document_id="DOC-T",
        kind="design_param",
        key=param_key,
        value=good_val,
        unit=unit,
        attrs={"doc_kind": "dpr_report", "road_category": "NH"},
        evidence_ids=["EV-T1"],
    )
    res_neg = run_all([ref_fact, good_fact], evs, rules_dir, "RUN-P3NEG")
    assert [o for o in res_neg.observations if o.rule_id == rule_id] == []


def test_p3_emits_nothing_when_no_reference_found(rules_dir: Path) -> None:
    evs = {"EV-T1": _ev("EV-T1", "DOC-T", 15, "dpr_report")}
    # Plain DPR design_param with no reference clause_ref Fact -> emits nothing
    dpr_plain = Fact(
        id="F-DPR-PLAIN",
        document_id="DOC-T",
        kind="design_param",
        key="carriageway_width",
        value=5.5,
        unit="m",
        attrs={"doc_kind": "dpr_report"},
        evidence_ids=["EV-T1"],
    )
    assert run_all([dpr_plain], evs, rules_dir, "RUN-P3NONE1").observations == []

    # Even if DPR carries required_min / clause attrs, absence of a reference clause_ref Fact emits nothing
    dpr_with_attrs = Fact(
        id="F-DPR-ATTRS",
        document_id="DOC-T",
        kind="design_param",
        key="vertical_clearance",
        value=4.5,
        unit="m",
        attrs={
            "doc_kind": "dpr_report",
            "required_min": 5.5,
            "clause_code": "IRC:5",
            "clause": "104.2",
            "edition": "2015",
            "structure_type": "vup",
        },
        evidence_ids=["EV-T1"],
    )
    assert run_all([dpr_with_attrs], evs, rules_dir, "RUN-P3NONE2").observations == []


def test_p3_unverified_reference_clause_ref_marks_unverified(rules_dir: Path) -> None:
    evs = {
        "EV-T1": _ev("EV-T1", "DOC-T", 15, "dpr_report"),
        "EV-R1": _ev("EV-R1", "DOC-R", 3, "reference"),
    }
    ref_fact = Fact(
        id="F-REF-UNV",
        document_id="DOC-R",
        kind="clause_ref",
        key="vertical_clearance",
        value=5.5,
        unit="m",
        attrs={
            "doc_kind": "reference",
            "code": "IRC:5",
            "clause": "104.2",
            "edition": "Unknown",
            "param_key": "vertical_clearance",
            "min_value": 5.5,
            "structure_type": "vup",
        },
        evidence_ids=["EV-R1"],
    )
    dpr_fact = Fact(
        id="F-DPR",
        document_id="DOC-T",
        kind="design_param",
        key="vertical_clearance",
        value=4.5,
        unit="m",
        attrs={"doc_kind": "dpr_report", "structure_type": "vup"},
        evidence_ids=["EV-T1"],
    )
    res = run_all([ref_fact, dpr_fact], evs, rules_dir, "RUN-P3UNV")
    obs = [o for o in res.observations if o.rule_id == "P3-TECH-VERTICAL-CLEARANCE"]
    assert len(obs) == 1
    assert obs[0].clause_refs[0].verified is False
    assert "clause to be verified against the current edition" in obs[0].summary


def test_p3_yaml_has_no_hardcoded_numeric_thresholds(rules_dir: Path) -> None:
    tech_rules = [r for r in load_rules(rules_dir) if r.category.value == "technical"]
    for rule in tech_rules:
        for k, v in rule.params.items():
            assert not isinstance(v, (int, float)), (
                f"P3 rule {rule.id} must not hardcode numeric threshold {k}={v} in YAML"
            )
