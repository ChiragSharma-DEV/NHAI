from __future__ import annotations

from pathlib import Path

from app.schemas import Evidence, Fact, Severity
from pipeline.checks import run_all
from pipeline.graph import (
    EDGE_IN_BOQ,
    EDGE_IN_DRAWING,
    EDGE_IN_SCHEDULE,
    EDGE_IN_TEXT,
    build_reconciliation_graph,
    get_edges_by_relation,
    get_structure_nodes,
    has_relation,
)
from pipeline.rules import load_rules


def _make_ev(eid: str, doc_id: str, page: int, source: str, doc_kind: str, chapter: str | None = None) -> Evidence:
    attrs = {"doc_kind": doc_kind}
    if chapter:
        attrs["chapter"] = chapter
    return Evidence(
        id=eid,
        document_id=doc_id,
        page=page,
        bbox=[0.1, 0.1, 0.9, 0.2],
        raw_text=eid,
        source=source,  # type: ignore[arg-type]
        attrs=attrs,
    )


def test_graph_nodes_and_edges() -> None:
    evs = {
        "EV-1": _make_ev("EV-1", "DOC-S", 1, "table", "schedule"),
        "EV-2": _make_ev("EV-2", "DOC-T", 5, "text", "dpr_report"),
        "EV-3": _make_ev("EV-3", "DOC-D", 1, "dxf", "drawing"),
        "EV-4": _make_ev("EV-4", "DOC-B", 1, "xlsx", "boq"),
    }
    facts = [
        Fact(id="F1", document_id="DOC-S", kind="structure", key="CUL-01", value="Box Culvert", attrs={"structure_id": "CUL-01", "doc_kind": "schedule"}, evidence_ids=["EV-1"]),
        Fact(id="F2", document_id="DOC-T", kind="structure", key="CUL-01", value="Box Culvert", attrs={"structure_id": "CUL-01", "doc_kind": "dpr_report"}, evidence_ids=["EV-2"]),
        Fact(id="F3", document_id="DOC-S", kind="structure", key="MJB-01", value="Major Bridge", attrs={"structure_id": "MJB-01", "doc_kind": "schedule"}, evidence_ids=["EV-1"]),
        Fact(id="F4", document_id="DOC-D", kind="structure", key="MJB-01", value="Major Bridge", attrs={"structure_id": "MJB-01", "doc_kind": "drawing"}, evidence_ids=["EV-3"]),
        Fact(id="F5", document_id="DOC-B", kind="boq_line", key="4.01", value=1000.0, attrs={"item_code": "4.01", "quantity": 10, "rate": 100}, evidence_ids=["EV-4"]),
    ]

    G = build_reconciliation_graph(facts, evs)
    snodes = get_structure_nodes(G)
    assert snodes == ["struct:CUL-01", "struct:MJB-01"]
    assert has_relation(G, "struct:CUL-01", EDGE_IN_SCHEDULE)
    assert has_relation(G, "struct:CUL-01", EDGE_IN_TEXT)
    assert not has_relation(G, "struct:CUL-01", EDGE_IN_DRAWING)
    assert has_relation(G, "struct:MJB-01", EDGE_IN_DRAWING)
    assert not has_relation(G, "struct:MJB-01", EDGE_IN_TEXT)
    assert has_relation(G, "boq:4.01", EDGE_IN_BOQ)
    edges = get_edges_by_relation(G, "struct:CUL-01")
    assert len(edges[EDGE_IN_SCHEDULE]) == 1


def test_p1_missing_in_drawing_positive_and_negative(rules_dir: Path) -> None:
    evs = {
        "EV-S1": _make_ev("EV-S1", "DOC-S", 10, "table", "schedule"),
        "EV-D1": _make_ev("EV-D1", "DOC-D", 1, "dxf", "drawing"),
    }
    # Positive: STR-02 in schedule, absent from drawing
    facts_pos = [
        Fact(id="F1", document_id="DOC-S", kind="structure", key="STR-01", value="Culvert", attrs={"structure_id": "STR-01", "structure_type": "culvert", "doc_kind": "schedule"}, evidence_ids=["EV-S1"]),
        Fact(id="F2", document_id="DOC-S", kind="structure", key="STR-02", value="Culvert", attrs={"structure_id": "STR-02", "structure_type": "culvert", "doc_kind": "schedule"}, evidence_ids=["EV-S1"]),
        Fact(id="F3", document_id="DOC-D", kind="structure", key="STR-01", value="Culvert", attrs={"structure_id": "STR-01", "structure_type": "culvert", "doc_kind": "drawing"}, evidence_ids=["EV-D1"]),
    ]
    res_pos = run_all(facts_pos, evs, rules_dir, "RUN-P1A")
    obs = [o for o in res_pos.observations if o.rule_id == "P1-STRUCT-MISSING-IN-DRAWING"]
    assert len(obs) == 1
    assert obs[0].severity == Severity.critical
    assert obs[0].expected is not None and obs[0].expected.value == "STR-02"
    assert obs[0].found is None

    # Negative: both present in drawing
    facts_neg = facts_pos + [
        Fact(id="F4", document_id="DOC-D", kind="structure", key="STR-02", value="Culvert", attrs={"structure_id": "STR-02", "structure_type": "culvert", "doc_kind": "drawing"}, evidence_ids=["EV-D1"]),
    ]
    res_neg = run_all(facts_neg, evs, rules_dir, "RUN-P1B")
    assert [o for o in res_neg.observations if o.rule_id == "P1-STRUCT-MISSING-IN-DRAWING"] == []


def test_p1_missing_in_text_positive_and_negative(rules_dir: Path) -> None:
    evs = {
        "EV-S1": _make_ev("EV-S1", "DOC-S", 10, "table", "schedule"),
        "EV-T1": _make_ev("EV-T1", "DOC-T", 20, "text", "dpr_report", chapter="Chapter 3"),
    }
    facts_pos = [
        Fact(id="F1", document_id="DOC-S", kind="structure", key="STR-10", value="Bridge", attrs={"structure_id": "STR-10", "doc_kind": "schedule"}, evidence_ids=["EV-S1"]),
        Fact(id="F2", document_id="DOC-T", kind="section", key="ch3", value="Structures", attrs={"doc_kind": "dpr_report"}, evidence_ids=["EV-T1"]),
    ]
    res_pos = run_all(facts_pos, evs, rules_dir, "RUN-P1C")
    obs = [o for o in res_pos.observations if o.rule_id == "P1-STRUCT-MISSING-IN-TEXT"]
    assert len(obs) == 1
    assert obs[0].found is None

    facts_neg = facts_pos + [
        Fact(id="F3", document_id="DOC-T", kind="structure", key="STR-10", value="Bridge", attrs={"structure_id": "STR-10", "doc_kind": "dpr_report"}, evidence_ids=["EV-T1"]),
    ]
    res_neg = run_all(facts_neg, evs, rules_dir, "RUN-P1D")
    assert [o for o in res_neg.observations if o.rule_id == "P1-STRUCT-MISSING-IN-TEXT"] == []


def test_p1_missing_in_schedule_positive_and_negative(rules_dir: Path) -> None:
    evs = {
        "EV-S1": _make_ev("EV-S1", "DOC-S", 10, "table", "schedule"),
        "EV-D1": _make_ev("EV-D1", "DOC-D", 3, "dxf", "drawing"),
    }
    facts_pos = [
        Fact(id="F0", document_id="DOC-S", kind="section", key="sched_hdr", value="Structures", attrs={"doc_kind": "schedule", "schedule_header": True}, evidence_ids=["EV-S1"]),
        Fact(id="F1", document_id="DOC-D", kind="structure", key="STR-99", value="VUP", attrs={"structure_id": "STR-99", "doc_kind": "drawing"}, evidence_ids=["EV-D1"]),
    ]
    res_pos = run_all(facts_pos, evs, rules_dir, "RUN-P1E")
    obs = [o for o in res_pos.observations if o.rule_id == "P1-STRUCT-MISSING-IN-SCHEDULE"]
    assert len(obs) == 1
    assert obs[0].expected is None
    assert obs[0].found is not None and obs[0].found.value == "STR-99"
    # Cites both drawing evidence and schedule page anchor
    assert "EV-D1" in obs[0].evidence_ids and "EV-S1" in obs[0].evidence_ids

    facts_neg = facts_pos + [
        Fact(id="F2", document_id="DOC-S", kind="structure", key="STR-99", value="VUP", attrs={"structure_id": "STR-99", "doc_kind": "schedule"}, evidence_ids=["EV-S1"]),
    ]
    res_neg = run_all(facts_neg, evs, rules_dir, "RUN-P1F")
    assert [o for o in res_neg.observations if o.rule_id == "P1-STRUCT-MISSING-IN-SCHEDULE"] == []


def test_p1_count_mismatch_canonical_template(rules_dir: Path) -> None:
    evs = {
        "EV-S1": _make_ev("EV-S1", "DOC-S", 12, "table", "schedule"),
        "EV-T1": _make_ev("EV-T1", "DOC-T", 41, "text", "dpr_report", chapter="Chapter 3"),
    }
    facts_pos = [
        Fact(id="F1", document_id="DOC-S", kind="quantity", key="culverts", value=4, unit="nos", attrs={"structure_type": "culvert", "chainage": "12+450", "doc_kind": "schedule"}, evidence_ids=["EV-S1"]),
        Fact(id="F2", document_id="DOC-T", kind="quantity", key="culverts", value=5, unit="nos", attrs={"structure_type": "culvert", "chainage": "12+450", "doc_kind": "dpr_report"}, evidence_ids=["EV-T1"]),
    ]
    res_pos = run_all(facts_pos, evs, rules_dir, "RUN-P1G")
    obs = [o for o in res_pos.observations if o.rule_id == "P1-COUNT-MISMATCH"]
    assert len(obs) == 1
    assert obs[0].summary == "Schedule lists 4 culverts for chainage 12+450; the DPR text states 5 (Chapter 3, p. 41)."
    assert obs[0].expected and obs[0].expected.value == 4
    assert obs[0].found and obs[0].found.value == 5

    facts_neg = [
        facts_pos[0],
        Fact(id="F2", document_id="DOC-T", kind="quantity", key="culverts", value=4, unit="nos", attrs={"structure_type": "culvert", "chainage": "12+450", "doc_kind": "dpr_report"}, evidence_ids=["EV-T1"]),
    ]
    res_neg = run_all(facts_neg, evs, rules_dir, "RUN-P1H")
    assert [o for o in res_neg.observations if o.rule_id == "P1-COUNT-MISMATCH"] == []

    # Range-based count: 2 culvert structure rows in schedule (10+000 to 15+000) vs quantity 3 in DPR text
    facts_range = [
        Fact(id="S1", document_id="DOC-S", kind="structure", key="C-1", value="Culvert", attrs={"structure_id": "C-1", "structure_type": "culvert", "chainage_m": 11000, "doc_kind": "schedule"}, evidence_ids=["EV-S1"]),
        Fact(id="S2", document_id="DOC-S", kind="structure", key="C-2", value="Culvert", attrs={"structure_id": "C-2", "structure_type": "culvert", "chainage_m": 13000, "doc_kind": "schedule"}, evidence_ids=["EV-S1"]),
        Fact(id="T1", document_id="DOC-T", kind="quantity", key="culverts", value=3, unit="nos", attrs={"structure_type": "culvert", "chainage_start": "10+000", "chainage_end": "15+000", "doc_kind": "dpr_report"}, evidence_ids=["EV-T1"]),
    ]
    res_range = run_all(facts_range, evs, rules_dir, "RUN-P1H2")
    obs_range = [o for o in res_range.observations if o.rule_id == "P1-COUNT-MISMATCH"]
    assert len(obs_range) == 1
    assert obs_range[0].expected and obs_range[0].expected.value == 2
    assert obs_range[0].found and obs_range[0].found.value == 3


def test_p1_span_dimension_mismatch_and_rule_severity(rules_dir: Path, tmp_path: Path) -> None:
    evs = {
        "EV-S1": _make_ev("EV-S1", "DOC-S", 5, "table", "schedule"),
        "EV-D1": _make_ev("EV-D1", "DOC-D", 2, "dxf", "drawing"),
    }
    facts_pos = [
        Fact(id="F1", document_id="DOC-S", kind="span", key="MJB-01:span", value="3x20.0", unit="m", attrs={"structure_id": "MJB-01", "doc_kind": "schedule"}, evidence_ids=["EV-S1"]),
        Fact(id="F2", document_id="DOC-D", kind="span", key="MJB-01:span", value="3x25.0", unit="m", attrs={"structure_id": "MJB-01", "doc_kind": "drawing"}, evidence_ids=["EV-D1"]),
    ]
    res_pos = run_all(facts_pos, evs, rules_dir, "RUN-P1I")
    obs = [o for o in res_pos.observations if o.rule_id == "P1-SPAN-DIM-MISMATCH"]
    assert len(obs) == 1
    assert obs[0].severity == Severity.major

    # Negative: 12000 mm == 12.0 m
    facts_neg = [
        Fact(id="F1", document_id="DOC-S", kind="dimension", key="BOX-01:width", value=12.0, unit="m", attrs={"structure_id": "BOX-01", "dimension_name": "width", "doc_kind": "schedule"}, evidence_ids=["EV-S1"]),
        Fact(id="F2", document_id="DOC-D", kind="dimension", key="BOX-01:width", value=12000, unit="mm", attrs={"structure_id": "BOX-01", "dimension_name": "width", "doc_kind": "drawing"}, evidence_ids=["EV-D1"]),
    ]
    res_neg = run_all(facts_neg, evs, rules_dir, "RUN-P1J")
    assert [o for o in res_neg.observations if o.rule_id == "P1-SPAN-DIM-MISMATCH"] == []

    # Verify severity comes strictly from rule definition (override YAML to critical in temp dir)
    custom_rules = tmp_path / "rules"
    custom_rules.mkdir()
    for p in rules_dir.glob("*.yaml"):
        txt = p.read_text(encoding="utf-8")
        if p.name == "p1_cross_document.yaml":
            txt = txt.replace("id: P1-SPAN-DIM-MISMATCH\n    category: cross_document\n    severity: major", "id: P1-SPAN-DIM-MISMATCH\n    category: cross_document\n    severity: critical")
        (custom_rules / p.name).write_text(txt, encoding="utf-8")
    loaded = {r.id: r for r in load_rules(custom_rules)}
    assert loaded["P1-SPAN-DIM-MISMATCH"].severity == Severity.critical
    res_custom = run_all(facts_pos, evs, custom_rules, "RUN-P1K")
    obs_custom = [o for o in res_custom.observations if o.rule_id == "P1-SPAN-DIM-MISMATCH"]
    assert obs_custom[0].severity == Severity.critical


def test_p1_chainage_mismatch_project_parameter(rules_dir: Path) -> None:
    evs = {
        "EV-S1": _make_ev("EV-S1", "DOC-S", 5, "table", "schedule"),
        "EV-D1": _make_ev("EV-D1", "DOC-D", 2, "dxf", "drawing"),
    }
    # Positive: 12+450 vs 12+470 (20 m > 10 m default project parameter)
    facts_pos = [
        Fact(id="F1", document_id="DOC-S", kind="chainage", key="CUL-05", value="12+450", attrs={"structure_id": "CUL-05", "doc_kind": "schedule"}, evidence_ids=["EV-S1"]),
        Fact(id="F2", document_id="DOC-D", kind="chainage", key="CUL-05", value="12+470", attrs={"structure_id": "CUL-05", "doc_kind": "drawing"}, evidence_ids=["EV-D1"]),
    ]
    res_pos = run_all(facts_pos, evs, rules_dir, "RUN-P1L")
    obs = [o for o in res_pos.observations if o.rule_id == "P1-CHAINAGE-MISMATCH"]
    assert len(obs) == 1
    assert "project parameter" in obs[0].summary.lower()
    assert "10 m" in obs[0].summary
    assert "irc" not in obs[0].summary.lower() and "morth" not in obs[0].summary.lower()

    # Negative: 12+450 vs 12+458 (8 m <= 10 m tolerance)
    facts_neg = [
        facts_pos[0],
        Fact(id="F2", document_id="DOC-D", kind="chainage", key="CUL-05", value="12+458", attrs={"structure_id": "CUL-05", "doc_kind": "drawing"}, evidence_ids=["EV-D1"]),
    ]
    res_neg = run_all(facts_neg, evs, rules_dir, "RUN-P1M")
    assert [o for o in res_neg.observations if o.rule_id == "P1-CHAINAGE-MISMATCH"] == []
