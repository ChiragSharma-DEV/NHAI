from __future__ import annotations

import re
from pathlib import Path

from app.schemas import Fact
from pipeline.checks import run_all
from pipeline.coverage import summarize_coverage
from tests.checks.fixtures import SEEDED_GROUND_TRUTH, build_seeded_fixture

_NUM_RE = re.compile(r"\b\d+(?:\.\d+)?\b")


def _extract_input_numbers(facts: list[Fact], evidence_by_id: dict, rules_dir: Path) -> set[str]:
    from pipeline.rules import load_rules

    allowed: set[str] = set()

    def _add_nums_from_text(text: str) -> None:
        for m in _NUM_RE.findall(text):
            allowed.add(m)
            if m.endswith(".0"):
                allowed.add(m[:-2])

    for f in facts:
        for val in [f.key, f.value, f.unit, *f.attrs.values()]:
            if val is not None:
                _add_nums_from_text(str(val))
    for ev in evidence_by_id.values():
        _add_nums_from_text(str(ev.page))
        _add_nums_from_text(ev.raw_text)
        for val in ev.attrs.values():
            if val is not None:
                _add_nums_from_text(str(val))
    for r in load_rules(rules_dir):
        for pval in r.params.values():
            if isinstance(pval, (int, float)):
                _add_nums_from_text(str(pval))
                if pval < 1:
                    _add_nums_from_text(str(pval * 100))
    return allowed


def test_seeded_fixture_exact_observations(rules_dir: Path) -> None:
    facts, evidence_by_id = build_seeded_fixture()
    run_id = "RUN-SEED0001"
    result = run_all(facts, evidence_by_id, rules_dir, run_id)

    assert len(result.observations) == len(SEEDED_GROUND_TRUTH), (
        f"Expected {len(SEEDED_GROUND_TRUTH)} observations, got {len(result.observations)}: "
        f"{[(o.rule_id, o.title) for o in result.observations]}"
    )

    for idx, (exp_rule_id, exp_sev, exp_substr) in enumerate(SEEDED_GROUND_TRUTH):
        obs = result.observations[idx]
        assert obs.id == f"OBS-{run_id}-{idx + 1:04d}"
        assert obs.run_id == run_id
        assert obs.rule_id == exp_rule_id
        assert obs.severity == exp_sev
        assert obs.ai_generated is True
        assert exp_substr.lower() in (obs.title + " " + obs.summary).lower()

        # Quality bar assertions
        assert obs.evidence_ids, f"{obs.rule_id} missing evidence_ids"
        for eid in obs.evidence_ids:
            assert eid in evidence_by_id, f"Unknown evidence id {eid} in {obs.rule_id}"
        assert obs.clause_refs, f"{obs.rule_id} missing clause_refs"
        assert obs.suggested_action.strip()
        assert obs.confidence in {"high", "medium", "low"}

        # expected/found null ONLY when absence is the finding
        if "MISSING" in obs.rule_id:
            assert (obs.expected is None) ^ (obs.found is None), (
                f"Absence finding {obs.rule_id} should have exactly one of expected/found null"
            )
        else:
            assert obs.expected is not None and obs.found is not None, (
                f"Non-absence finding {obs.rule_id} must set both expected and found"
            )


def test_seeded_fixture_no_ungrounded_numbers(rules_dir: Path) -> None:
    facts, evidence_by_id = build_seeded_fixture()
    result = run_all(facts, evidence_by_id, rules_dir, "RUN-NUMCHK01")
    allowed = _extract_input_numbers(facts, evidence_by_id, rules_dir)

    for obs in result.observations:
        found_nums = _NUM_RE.findall(obs.summary)
        for n in found_nums:
            norm_n = n[:-2] if n.endswith(".0") else n
            assert n in allowed or norm_n in allowed, (
                f"Observation {obs.rule_id} summary introduced ungrounded number '{n}': {obs.summary}"
            )


def test_seeded_fixture_coverage_invariants(rules_dir: Path) -> None:
    facts, evidence_by_id = build_seeded_fixture()
    result = run_all(facts, evidence_by_id, rules_dir, "RUN-COV0001")

    summary = summarize_coverage(result.coverage_units)
    assert summary.total == len(result.coverage_units)
    for doc_cov in summary.by_document:
        doc_units = [u for u in result.coverage_units if u.document_id == doc_cov.document_id]
        checked = sum(1 for u in doc_units if u.checked)
        unchecked = sum(1 for u in doc_units if not u.checked)
        assert checked == doc_cov.checked
        assert checked + unchecked == doc_cov.total

    for u in result.coverage_units:
        assert u.id.startswith(f"CU-{u.document_id}-")
        if u.checked:
            assert len(u.rules_applied) > 0
            assert u.unchecked_reason is None
        else:
            assert len(u.rules_applied) == 0
            assert u.unchecked_reason in {
                "unreadable_scan",
                "no_applicable_rule",
                "parse_failed",
                "out_of_scope",
            }

    # Verify unreadable scan and standalone chainage were captured as unchecked with proper reasons
    reasons_by_doc = {
        (u.document_id, u.unchecked_reason)
        for u in result.coverage_units
        if not u.checked
    }
    assert ("DOC-TXT-01", "unreadable_scan") in reasons_by_doc
    assert ("DOC-TXT-01", "no_applicable_rule") in reasons_by_doc


def test_seeded_fixture_is_deterministic(rules_dir: Path) -> None:
    facts, evidence_by_id = build_seeded_fixture()
    r1 = run_all(facts, evidence_by_id, rules_dir, "RUN-DET0001")
    r2 = run_all(facts, evidence_by_id, rules_dir, "RUN-DET0001")

    assert [o.model_dump(exclude={"created_at"}) for o in r1.observations] == [
        o.model_dump(exclude={"created_at"}) for o in r2.observations
    ]
    assert [u.model_dump() for u in r1.coverage_units] == [
        u.model_dump() for u in r2.coverage_units
    ]
