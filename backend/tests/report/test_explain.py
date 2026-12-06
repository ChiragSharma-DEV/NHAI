"""Tests for pipeline.explain.enrich template grounding and optional LLM fallback."""

from __future__ import annotations

import io
import json
import re
import sys
import urllib.error
from pathlib import Path
from typing import Self

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[2]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.schemas import (
    Category,
    ClauseRef,
    Evidence,
    Fact,
    Observation,
    ObservationContext,
    Severity,
    Value,
)
from pipeline.checks import run_all
from pipeline.explain import enrich
from tests.checks.fixtures import build_seeded_fixture

_NUM_RE = re.compile(r"\b\d+(?:\.\d+)?\b")


def test_enrich_template_sparse_and_unverified_clause() -> None:
    ev = Evidence(
        id="EV-DOC-aaaa1111-00001",
        document_id="DOC-aaaa1111",
        page=5,
        raw_text="Proposed vertical clearance = 4.8 m at VUP-01.",
        source="text",
    )
    fact = Fact(
        id="FT-DOC-aaaa1111-00001",
        document_id="DOC-aaaa1111",
        kind="design_param",
        key="vertical_clearance",
        value=4.8,
        unit="m",
        evidence_ids=[ev.id],
    )
    obs = Observation(
        id="OBS-RUN-11111111-0001",
        run_id="RUN-11111111",
        rule_id="P3-TECH-VERTICAL-CLEARANCE",
        category=Category.technical,
        severity=Severity.critical,
        title="Vertical clearance below standard",
        summary="",
        expected=Value(value=5.5, unit="m", evidence_ids=[]),
        found=Value(value=4.8, unit="m", evidence_ids=[ev.id]),
        evidence_ids=[ev.id],
        clause_refs=[ClauseRef(code="IRC:SP:84", clause="Cl. 7.3", edition="2019", verified=False)],
        suggested_action="",
        confidence="high",
        context=ObservationContext(structure_id="VUP-01"),
        ai_generated=True,
        created_at="2026-12-06T10:00:00Z",
    )

    enriched = enrich(obs, {fact.id: fact}, {ev.id: ev})
    assert enriched.ai_generated is True
    assert enriched.severity == Severity.critical
    assert enriched.expected == obs.expected
    assert enriched.found == obs.found
    assert "5.5 m" in enriched.summary
    assert "4.8 m" in enriched.summary
    assert "p. 5" in enriched.summary
    assert "clause to be verified" in enriched.summary.lower()
    assert "approver" in enriched.suggested_action.lower()

    # Idempotency
    enriched_twice = enrich(enriched, {fact.id: fact}, {ev.id: ev})
    assert enriched_twice.summary == enriched.summary
    assert enriched_twice.suggested_action == enriched.suggested_action


def test_enrich_preserves_numbers_across_seeded_fixture() -> None:
    facts, evidence_by_id = build_seeded_fixture()
    facts_by_id = {f.id: f for f in facts}
    rules_dir = BACKEND_DIR / "pipeline" / "rules" / "definitions"
    checks_result = run_all(facts, evidence_by_id, rules_dir, "RUN-EXPL0001")

    for obs in checks_result.observations:
        orig_nums = set(_NUM_RE.findall(obs.summary))
        enriched = enrich(obs, facts_by_id, evidence_by_id)
        new_nums = set(_NUM_RE.findall(enriched.summary))
        assert orig_nums.issubset(new_nums), f"Dropped number in {obs.rule_id}"
        assert enriched.expected == obs.expected
        assert enriched.found == obs.found
        assert enriched.severity == obs.severity
        assert enriched.ai_generated is True

        # Every number in enriched summary/action must exist in obs or inputs
        allowed_nums: set[str] = set(_NUM_RE.findall(obs.summary + " " + obs.title + " " + obs.suggested_action))
        for f in facts:
            allowed_nums.update(_NUM_RE.findall(f"{f.key} {f.value} {f.unit} {f.attrs}"))
        for ev in evidence_by_id.values():
            allowed_nums.update(_NUM_RE.findall(f"{ev.page} {ev.raw_text} {ev.attrs}"))
        for cr in obs.clause_refs:
            allowed_nums.update(_NUM_RE.findall(f"{cr.code} {cr.clause} {cr.edition}"))
        for n in _NUM_RE.findall(enriched.summary + " " + enriched.suggested_action):
            norm = n.removesuffix(".0")
            assert n in allowed_nums or norm in allowed_nums, (
                f"Ungrounded number {n!r} introduced in {obs.rule_id}"
            )


def test_enrich_ollama_rejects_hallucinated_number_and_falls_back(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ev = Evidence(
        id="EV-DOC-bbbb2222-00001",
        document_id="DOC-bbbb2222",
        page=2,
        raw_text="Span arrangement 3 x 25 m.",
        source="text",
    )
    obs = Observation(
        id="OBS-RUN-22222222-0001",
        run_id="RUN-22222222",
        rule_id="P1-SPAN-DIM-MISMATCH",
        category=Category.cross_document,
        severity=Severity.major,
        title="Span mismatch on MJB-01",
        summary="Schedule lists 3 x 25 m whereas drawing shows 3 x 30 m (p. 2).",
        expected=Value(value="3 x 25 m", unit="m", evidence_ids=[ev.id]),
        found=Value(value="3 x 30 m", unit="m", evidence_ids=[ev.id]),
        evidence_ids=[ev.id],
        clause_refs=[ClauseRef(code="IRC:5", clause="Cl. 101", edition="2015", verified=True)],
        suggested_action="Verify span arrangement on GAD.",
        confidence="high",
        context=ObservationContext(structure_id="MJB-01"),
        ai_generated=True,
        created_at="2026-12-06T10:00:00Z",
    )

    monkeypatch.setenv("OLLAMA_MODEL", "llama3.1:8b")

    class _FakeResp:
        def __init__(self, payload: dict[str, object]) -> None:
            self._buf = io.BytesIO(json.dumps(payload).encode("utf-8"))

        def read(self) -> bytes:
            return self._buf.read()

        def __enter__(self) -> Self:
            return self

        def __exit__(self, *args: object) -> None:
            return None

    # Hallucinates ungrounded number 999 -> must be rejected in favor of template
    monkeypatch.setattr(
        "urllib.request.urlopen",
        lambda req, timeout=5.0: _FakeResp(
            {
                "response": json.dumps(
                    {
                        "summary": "Schedule lists 3 x 25 m whereas drawing shows 3 x 30 m (p. 2) and cost 999 Cr.",
                        "suggested_action": "Verify span arrangement on GAD.",
                    }
                )
            }
        ),
    )
    enriched_hallucinated = enrich(obs, {}, {ev.id: ev})
    assert "999" not in enriched_hallucinated.summary
    assert "3 x 25 m" in enriched_hallucinated.summary

    # Unreachable Ollama -> graceful template fallback
    def _raise_url_err(req: object, timeout: float = 5.0) -> object:
        raise urllib.error.URLError("connection refused")

    monkeypatch.setattr("urllib.request.urlopen", _raise_url_err)
    enriched_offline = enrich(obs, {}, {ev.id: ev})
    assert "3 x 25 m" in enriched_offline.summary
    assert enriched_offline.ai_generated is True
