from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from app.schemas import (
    Category,
    ChecksResult,
    Evidence,
    Fact,
    Observation,
    ObsStatus,
    Rule,
    Severity,
)
from pipeline.checks.evaluators_p1 import (
    check_chainage_mismatch,
    check_count_mismatch,
    check_span_dimension_mismatch,
    check_structure_missing_in_drawing,
    check_structure_missing_in_schedule,
    check_structure_missing_in_text,
)
from pipeline.checks.evaluators_p2 import (
    check_boq_duplicate_codes,
    check_boq_line_arithmetic,
    check_boq_total,
    check_schedule_total,
)
from pipeline.checks.evaluators_p3 import check_design_param_bound
from pipeline.checks.evaluators_p4 import (
    check_optional_sections,
    check_required_sections,
)
from pipeline.checks.evaluators_p5 import check_code_edition_drift
from pipeline.checks.models import EvalContext, RawObservation
from pipeline.coverage.tracker import CoverageTracker, build_coverage_units
from pipeline.graph.builder import build_reconciliation_graph, infer_doc_role_for_fact
from pipeline.rules import load_rules

EvaluatorFn = Callable[[Rule, EvalContext], list[RawObservation]]

EVALUATOR_REGISTRY: dict[str, EvaluatorFn] = {
    "check_structure_missing_in_drawing": check_structure_missing_in_drawing,
    "check_structure_missing_in_text": check_structure_missing_in_text,
    "check_structure_missing_in_schedule": check_structure_missing_in_schedule,
    "check_count_mismatch": check_count_mismatch,
    "check_span_dimension_mismatch": check_span_dimension_mismatch,
    "check_chainage_mismatch": check_chainage_mismatch,
    "check_boq_line_arithmetic": check_boq_line_arithmetic,
    "check_boq_total": check_boq_total,
    "check_boq_duplicate_codes": check_boq_duplicate_codes,
    "check_schedule_total": check_schedule_total,
    "check_design_param_bound": check_design_param_bound,
    "check_required_sections": check_required_sections,
    "check_optional_sections": check_optional_sections,
    "check_code_edition_drift": check_code_edition_drift,
}

_CATEGORY_PRIORITY = {
    Category.cross_document: 1,
    Category.arithmetic: 2,
    Category.technical: 3,
    Category.completeness: 4,
    Category.code_reference: 5,
}


def run_all(
    facts: list[Fact],
    evidence_by_id: dict[str, Evidence],
    rules_dir: Path,
    run_id: str,
) -> ChecksResult:
    """
    Deterministic check execution entry point per CONTRACT section 5.
    """
    rules = load_rules(rules_dir)
    ordered_rules = [
        r
        for _, r in sorted(
            enumerate(rules),
            key=lambda pair: (_CATEGORY_PRIORITY.get(pair[1].category, 99), pair[0]),
        )
    ]

    graph = build_reconciliation_graph(facts, evidence_by_id)
    tracker = CoverageTracker()
    facts_by_id = {f.id: f for f in facts}
    fact_roles = {f.id: infer_doc_role_for_fact(f, evidence_by_id) for f in facts}

    ctx = EvalContext(
        run_id=run_id,
        facts=facts,
        facts_by_id=facts_by_id,
        evidence_by_id=evidence_by_id,
        graph=graph,
        tracker=tracker,
        fact_roles=fact_roles,
    )

    raw_observations: list[RawObservation] = []
    for rule in ordered_rules:
        evaluator = EVALUATOR_REGISTRY.get(rule.evaluator)
        if evaluator is None:
            raise ValueError(
                f"Unknown evaluator '{rule.evaluator}' referenced by rule '{rule.id}'"
            )
        raw_observations.extend(evaluator(rule, ctx))

    now_iso = datetime.now(timezone.utc).isoformat()
    observations: list[Observation] = []
    for idx, raw in enumerate(raw_observations, start=1):
        observations.append(
            Observation(
                id=f"OBS-{run_id}-{idx:04d}",
                run_id=run_id,
                rule_id=raw.rule_id,
                category=Category(raw.category),
                severity=Severity(raw.severity),
                title=raw.title,
                summary=raw.summary,
                expected=raw.expected,
                found=raw.found,
                evidence_ids=raw.evidence_ids,
                clause_refs=raw.clause_refs,
                suggested_action=raw.suggested_action,
                confidence=raw.confidence,
                context=raw.context,
                status=ObsStatus.open,
                ai_generated=True,
                decision=None,
                precedent_count=0,
                created_at=now_iso,
            )
        )

    coverage_units = build_coverage_units(
        facts=facts,
        evidence_by_id=evidence_by_id,
        run_id=run_id,
        tracker=tracker,
    )

    return ChecksResult(
        observations=observations,
        coverage_units=coverage_units,
    )
