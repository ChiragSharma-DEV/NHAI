from __future__ import annotations

from pathlib import Path

from app.schemas import Evidence, Fact, Severity
from pipeline.checks import run_all


def _ev(eid: str, doc_id: str, page: int, source: str = "xlsx", doc_kind: str = "boq") -> Evidence:
    return Evidence(
        id=eid,
        document_id=doc_id,
        page=page,
        bbox=[0.1, 0.1, 0.9, 0.2],
        raw_text=eid,
        source=source,  # type: ignore[arg-type]
        attrs={"doc_kind": doc_kind},
    )


def test_p2_boq_line_arithmetic_positive_and_negative(rules_dir: Path) -> None:
    evs = {"EV-B1": _ev("EV-B1", "DOC-B1", 1)}

    # Positive: 100 * 1000 = 100000, stated 101000 (1% error > 0.5%)
    facts_pos = [
        Fact(id="F1", document_id="DOC-B1", kind="boq_line", key="1.01", value=101000.0, unit="INR", attrs={"item_code": "1.01", "quantity": 100, "rate": 1000, "unit": "cum"}, evidence_ids=["EV-B1"]),
    ]
    res_pos = run_all(facts_pos, evs, rules_dir, "RUN-P2A")
    obs = [o for o in res_pos.observations if o.rule_id == "P2-BOQ-LINE-ARITHMETIC"]
    assert len(obs) == 1
    assert obs[0].severity == Severity.major
    assert obs[0].expected and obs[0].expected.value == 100000.0
    assert obs[0].found and obs[0].found.value == 101000.0

    # Negative 1: within 0.5% tolerance (100 * 1000 = 100000, stated 100400 -> 0.4%)
    facts_neg1 = [
        Fact(id="F1", document_id="DOC-B1", kind="boq_line", key="1.01", value=100400.0, unit="INR", attrs={"item_code": "1.01", "quantity": 100, "rate": 1000, "unit": "cum"}, evidence_ids=["EV-B1"]),
    ]
    assert [o for o in run_all(facts_neg1, evs, rules_dir, "RUN-P2B").observations if o.rule_id == "P2-BOQ-LINE-ARITHMETIC"] == []

    # Negative 2: within Rs 1 tolerance for small item (1 * 50 = 50, stated 50.80 -> Rs 0.80 <= Rs 1 even though > 0.5%)
    facts_neg2 = [
        Fact(id="F1", document_id="DOC-B1", kind="boq_line", key="1.02", value=50.80, unit="INR", attrs={"item_code": "1.02", "quantity": 1, "rate": 50, "unit": "nos"}, evidence_ids=["EV-B1"]),
    ]
    assert [o for o in run_all(facts_neg2, evs, rules_dir, "RUN-P2C").observations if o.rule_id == "P2-BOQ-LINE-ARITHMETIC"] == []


def test_p2_boq_total_positive_and_negative(rules_dir: Path) -> None:
    evs = {"EV-B1": _ev("EV-B1", "DOC-B1", 1), "EV-B2": _ev("EV-B2", "DOC-B1", 2)}
    lines = [
        Fact(id="F1", document_id="DOC-B1", kind="boq_line", key="1.01", value=10000.0, unit="INR", attrs={"item_code": "1.01", "quantity": 10, "rate": 1000}, evidence_ids=["EV-B1"]),
        Fact(id="F2", document_id="DOC-B1", kind="boq_line", key="1.02", value=20000.0, unit="INR", attrs={"item_code": "1.02", "quantity": 20, "rate": 1000}, evidence_ids=["EV-B1"]),
    ]
    # Positive: stated 35000 vs sum 30000
    res_pos = run_all(lines + [Fact(id="F3", document_id="DOC-B1", kind="total", key="boq_total", value=35000.0, unit="INR", attrs={"total_type": "boq"}, evidence_ids=["EV-B2"])], evs, rules_dir, "RUN-P2D")
    obs = [o for o in res_pos.observations if o.rule_id == "P2-BOQ-TOTAL-MISMATCH"]
    assert len(obs) == 1
    assert obs[0].expected and obs[0].expected.value == 30000.0
    assert obs[0].found and obs[0].found.value == 35000.0

    # Negative: stated 30000 matches sum
    res_neg = run_all(lines + [Fact(id="F3", document_id="DOC-B1", kind="total", key="boq_total", value=30000.0, unit="INR", attrs={"total_type": "boq"}, evidence_ids=["EV-B2"])], evs, rules_dir, "RUN-P2E")
    assert [o for o in res_neg.observations if o.rule_id == "P2-BOQ-TOTAL-MISMATCH"] == []


def test_p2_boq_total_filters_by_table_id(rules_dir: Path) -> None:
    evs = {
        "EV-S1": Evidence(id="EV-S1", document_id="DOC-B2", page=1, bbox=[0.1, 0.1, 0.9, 0.2], table_id="Earthwork", raw_text="s1", source="xlsx", attrs={"doc_kind": "boq"}),
        "EV-S2": Evidence(id="EV-S2", document_id="DOC-B2", page=2, bbox=[0.1, 0.1, 0.9, 0.2], table_id="Pavement", raw_text="s2", source="xlsx", attrs={"doc_kind": "boq"}),
    }
    # Multi-sheet workbook: each sheet has its own subtotal matching its own table_id lines.
    # Even if boq_section is absent or differs, table_id isolates each sheet cleanly.
    balanced_facts = [
        Fact(id="F1", document_id="DOC-B2", kind="boq_line", key="1.01", value=10000.0, unit="INR", attrs={"item_code": "1.01", "quantity": 10, "rate": 1000, "table_id": "Earthwork"}, evidence_ids=["EV-S1"]),
        Fact(id="F2", document_id="DOC-B2", kind="total", key="Subtotal Earthwork", value=10000.0, unit="INR", attrs={"total_type": "boq", "table_id": "Earthwork"}, evidence_ids=["EV-S1"]),
        Fact(id="F3", document_id="DOC-B2", kind="boq_line", key="2.01", value=25000.0, unit="INR", attrs={"item_code": "2.01", "quantity": 25, "rate": 1000, "table_id": "Pavement"}, evidence_ids=["EV-S2"]),
        Fact(id="F4", document_id="DOC-B2", kind="total", key="Subtotal Pavement", value=25000.0, unit="INR", attrs={"total_type": "boq", "table_id": "Pavement"}, evidence_ids=["EV-S2"]),
    ]
    res_bal = run_all(balanced_facts, evs, rules_dir, "RUN-P2TID-NEG")
    assert [o for o in res_bal.observations if o.rule_id == "P2-BOQ-TOTAL-MISMATCH"] == []

    # Positive: Pavement sheet total is wrong (25000 vs 30000) while Earthwork is balanced
    mismatch_facts = balanced_facts[:-1] + [
        Fact(id="F4", document_id="DOC-B2", kind="total", key="Subtotal Pavement", value=30000.0, unit="INR", attrs={"total_type": "boq", "table_id": "Pavement"}, evidence_ids=["EV-S2"]),
    ]
    res_pos = run_all(mismatch_facts, evs, rules_dir, "RUN-P2TID-POS")
    obs = [o for o in res_pos.observations if o.rule_id == "P2-BOQ-TOTAL-MISMATCH"]
    assert len(obs) == 1
    assert obs[0].expected and obs[0].expected.value == 25000.0
    assert obs[0].found and obs[0].found.value == 30000.0


def test_p2_boq_duplicate_codes_positive_and_negative(rules_dir: Path) -> None:
    evs = {"EV-B1": _ev("EV-B1", "DOC-B1", 1), "EV-B2": _ev("EV-B2", "DOC-B1", 2)}
    facts_pos = [
        Fact(id="F1", document_id="DOC-B1", kind="boq_line", key="2.01", value=50000.0, unit="INR", attrs={"item_code": "2.01", "quantity": 50, "rate": 1000, "unit": "cum"}, evidence_ids=["EV-B1"]),
        Fact(id="F2", document_id="DOC-B1", kind="boq_line", key="2.01", value=75000.0, unit="INR", attrs={"item_code": "2.01", "quantity": 75, "rate": 1000, "unit": "cum"}, evidence_ids=["EV-B2"]),
    ]
    obs = [o for o in run_all(facts_pos, evs, rules_dir, "RUN-P2F").observations if o.rule_id == "P2-BOQ-DUPLICATE-CODE"]
    assert len(obs) == 1

    # Negative: identical quantity on duplicate code
    facts_neg = [
        facts_pos[0],
        Fact(id="F2", document_id="DOC-B1", kind="boq_line", key="2.01", value=50000.0, unit="INR", attrs={"item_code": "2.01", "quantity": 50, "rate": 1000, "unit": "cum"}, evidence_ids=["EV-B2"]),
    ]
    assert [o for o in run_all(facts_neg, evs, rules_dir, "RUN-P2G").observations if o.rule_id == "P2-BOQ-DUPLICATE-CODE"] == []


def test_p2_schedule_total_positive_and_negative(rules_dir: Path) -> None:
    evs = {"EV-S1": _ev("EV-S1", "DOC-S1", 3, source="table", doc_kind="schedule")}
    rows = [
        Fact(id="F1", document_id="DOC-S1", kind="structure", key="C-1", value="Culvert", attrs={"structure_id": "C-1", "structure_type": "culvert", "doc_kind": "schedule"}, evidence_ids=["EV-S1"]),
        Fact(id="F2", document_id="DOC-S1", kind="structure", key="C-2", value="Culvert", attrs={"structure_id": "C-2", "structure_type": "culvert", "doc_kind": "schedule"}, evidence_ids=["EV-S1"]),
    ]
    # Positive: 2 culvert rows vs stated total 3
    res_pos = run_all(rows + [Fact(id="F3", document_id="DOC-S1", kind="total", key="culvert_total", value=3, unit="nos", attrs={"structure_type": "culvert", "doc_kind": "schedule"}, evidence_ids=["EV-S1"])], evs, rules_dir, "RUN-P2H")
    obs = [o for o in res_pos.observations if o.rule_id == "P2-SCHEDULE-TOTAL-MISMATCH"]
    assert len(obs) == 1
    assert obs[0].expected and obs[0].expected.value == 2
    assert obs[0].found and obs[0].found.value == 3

    # Negative 1: total matches (2)
    res_neg1 = run_all(rows + [Fact(id="F3", document_id="DOC-S1", kind="total", key="culvert_total", value=2, unit="nos", attrs={"structure_type": "culvert", "doc_kind": "schedule"}, evidence_ids=["EV-S1"])], evs, rules_dir, "RUN-P2I")
    assert [o for o in res_neg1.observations if o.rule_id == "P2-SCHEDULE-TOTAL-MISMATCH"] == []

    # Negative 2: no schedule total exists
    res_neg2 = run_all(rows, evs, rules_dir, "RUN-P2J")
    assert [o for o in res_neg2.observations if o.rule_id == "P2-SCHEDULE-TOTAL-MISMATCH"] == []
