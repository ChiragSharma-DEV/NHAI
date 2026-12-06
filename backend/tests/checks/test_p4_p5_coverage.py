from __future__ import annotations

from pathlib import Path

from app.schemas import Evidence, Fact, Severity
from pipeline.checks import run_all
from pipeline.coverage import summarize_coverage


def _ev(eid: str, doc_id: str, page: int, doc_kind: str, source: str = "text", attrs: dict | None = None) -> Evidence:
    merged = {"doc_kind": doc_kind}
    if attrs:
        merged.update(attrs)
    return Evidence(
        id=eid,
        document_id=doc_id,
        page=page,
        bbox=[0.1, 0.1, 0.9, 0.2],
        raw_text=eid,
        source=source,  # type: ignore[arg-type]
        attrs=merged,
    )


def test_p4_missing_required_section_from_toc_positive_and_negative(rules_dir: Path) -> None:
    evs = {
        "EV-TOC": _ev("EV-TOC", "DOC-T", 2, "dpr_report", attrs={"chapter": "Table of Contents"}),
        "EV-B1": _ev("EV-B1", "DOC-T", 5, "dpr_report"),
    }
    toc_facts = [
        Fact(id="F-TOC-1", document_id="DOC-T", kind="section", key="toc:1", value="Introduction", attrs={"doc_kind": "dpr_report", "in_toc": True, "section_name": "Introduction"}, evidence_ids=["EV-TOC"]),
        Fact(id="F-TOC-2", document_id="DOC-T", kind="section", key="toc:2", value="Geotechnical Investigation", attrs={"doc_kind": "dpr_report", "in_toc": True, "section_name": "Geotechnical Investigation"}, evidence_ids=["EV-TOC"]),
    ]
    body_intro = Fact(id="F-B-1", document_id="DOC-T", kind="section", key="sec:1", value="Introduction", attrs={"doc_kind": "dpr_report", "in_toc": False, "section_name": "Introduction"}, evidence_ids=["EV-B1"])

    res_pos = run_all(toc_facts + [body_intro], evs, rules_dir, "RUN-P4A")
    obs = [o for o in res_pos.observations if o.rule_id == "P4-MISSING-REQUIRED-SECTION"]
    assert len(obs) == 1
    assert obs[0].severity == Severity.major
    assert obs[0].found is None
    assert "EV-TOC" in obs[0].evidence_ids

    # Negative: body includes Geotechnical Investigation
    body_geo = Fact(id="F-B-2", document_id="DOC-T", kind="section", key="sec:2", value="Geotechnical Investigation", attrs={"doc_kind": "dpr_report", "in_toc": False, "section_name": "Geotechnical Investigation"}, evidence_ids=["EV-B1"])
    res_neg = run_all(toc_facts + [body_intro, body_geo], evs, rules_dir, "RUN-P4B")
    assert [o for o in res_neg.observations if o.rule_id == "P4-MISSING-REQUIRED-SECTION"] == []


def test_p4_missing_optional_section_positive_and_negative(rules_dir: Path) -> None:
    evs = {
        "EV-R1": _ev("EV-R1", "DOC-R", 1, "reference"),
        "EV-TOC": _ev("EV-TOC", "DOC-T", 2, "dpr_report"),
        "EV-B1": _ev("EV-B1", "DOC-T", 10, "dpr_report"),
    }
    ref_opt = Fact(
        id="F-REF-OPT",
        document_id="DOC-R",
        kind="section",
        key="value_engineering",
        value="Value Engineering",
        attrs={"doc_kind": "reference", "optional": True, "section_name": "Value Engineering"},
        evidence_ids=["EV-R1"],
    )
    toc = Fact(id="F-TOC", document_id="DOC-T", kind="section", key="toc:1", value="Introduction", attrs={"doc_kind": "dpr_report", "in_toc": True}, evidence_ids=["EV-TOC"])
    body = Fact(id="F-B1", document_id="DOC-T", kind="section", key="sec:1", value="Introduction", attrs={"doc_kind": "dpr_report"}, evidence_ids=["EV-B1"])

    res_pos = run_all([ref_opt, toc, body], evs, rules_dir, "RUN-P4C")
    obs = [o for o in res_pos.observations if o.rule_id == "P4-MISSING-OPTIONAL-SECTION"]
    assert len(obs) == 1
    assert obs[0].severity == Severity.advisory

    body_opt = Fact(id="F-B2", document_id="DOC-T", kind="section", key="sec:2", value="Value Engineering", attrs={"doc_kind": "dpr_report"}, evidence_ids=["EV-B1"])
    res_neg = run_all([ref_opt, toc, body, body_opt], evs, rules_dir, "RUN-P4D")
    assert [o for o in res_neg.observations if o.rule_id == "P4-MISSING-OPTIONAL-SECTION"] == []


def test_p5_code_edition_drift_positive_and_negative(rules_dir: Path) -> None:
    evs = {
        "EV-R1": _ev("EV-R1", "DOC-R", 1, "reference"),
        "EV-T1": _ev("EV-T1", "DOC-T", 18, "dpr_report"),
    }
    ref = Fact(
        id="F-REF",
        document_id="DOC-R",
        kind="clause_ref",
        key="IRC:SP:84",
        value="2019",
        attrs={"doc_kind": "reference", "code": "IRC:SP:84", "clause": "1.1", "edition": "2019"},
        evidence_ids=["EV-R1"],
    )
    old_cite = Fact(
        id="F-OLD",
        document_id="DOC-T",
        kind="clause_ref",
        key="IRC:SP:84",
        value="2014",
        attrs={"doc_kind": "dpr_report", "code": "IRC:SP:84", "clause": "2.4", "edition": "2014"},
        evidence_ids=["EV-T1"],
    )
    res_pos = run_all([ref, old_cite], evs, rules_dir, "RUN-P5A")
    obs = [o for o in res_pos.observations if o.rule_id == "P5-CODE-EDITION-DRIFT"]
    assert len(obs) == 1
    assert obs[0].severity == Severity.advisory
    assert obs[0].expected and obs[0].expected.value == "2019"
    assert obs[0].found and obs[0].found.value == "2014"

    # Negative: same edition (2019)
    curr_cite = Fact(
        id="F-CUR",
        document_id="DOC-T",
        kind="clause_ref",
        key="IRC:SP:84",
        value="2019",
        attrs={"doc_kind": "dpr_report", "code": "IRC:SP:84", "clause": "2.4", "edition": "2019"},
        evidence_ids=["EV-T1"],
    )
    res_neg = run_all([ref, curr_cite], evs, rules_dir, "RUN-P5B")
    assert [o for o in res_neg.observations if o.rule_id == "P5-CODE-EDITION-DRIFT"] == []


def test_coverage_all_unchecked_reasons_and_totals(rules_dir: Path) -> None:
    evs = {
        "EV-B1": _ev("EV-B1", "DOC-MIX", 1, "boq", source="xlsx"),
        "EV-SCAN": _ev("EV-SCAN", "DOC-MIX", 2, "dpr_report", source="ocr", attrs={"unreadable_scan": True}),
        "EV-OOS": _ev("EV-OOS", "DOC-MIX", 3, "dpr_report", source="text"),
        "EV-NOAPP": _ev("EV-NOAPP", "DOC-MIX", 4, "dpr_report", source="text"),
    }
    facts = [
        # Valid BOQ line -> checked=True
        Fact(id="F1", document_id="DOC-MIX", kind="boq_line", key="1.01", value=1000.0, unit="INR", attrs={"item_code": "1.01", "quantity": 10, "rate": 100}, evidence_ids=["EV-B1"]),
        # Broken BOQ line -> parse_failed
        Fact(id="F2", document_id="DOC-MIX", kind="boq_line", key="1.02", value=None, unit="INR", attrs={"item_code": "1.02", "quantity": "bad", "rate": 100}, evidence_ids=["EV-B1"]),
        # Out of scope chainage -> out_of_scope
        Fact(id="F3", document_id="DOC-MIX", kind="chainage", key="oos_ch", value="0+100", attrs={"out_of_scope": True, "doc_kind": "dpr_report"}, evidence_ids=["EV-OOS"]),
        # Standalone chainage -> no_applicable_rule
        Fact(id="F4", document_id="DOC-MIX", kind="chainage", key="plain_ch", value="1+200", attrs={"doc_kind": "dpr_report"}, evidence_ids=["EV-NOAPP"]),
    ]

    res = run_all(facts, evs, rules_dir, "RUN-COVMX")
    summary = summarize_coverage(res.coverage_units)
    assert len(summary.by_document) == 1
    doc = summary.by_document[0]
    assert doc.total == 5
    assert doc.checked == 1
    unchecked = [u for u in res.coverage_units if not u.checked]
    assert len(unchecked) == 4
    assert doc.checked + len(unchecked) == doc.total
    reasons = {u.unchecked_reason for u in unchecked}
    assert reasons == {"unreadable_scan", "parse_failed", "out_of_scope", "no_applicable_rule"}
