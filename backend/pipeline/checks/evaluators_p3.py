from __future__ import annotations

from typing import Any

from app.schemas import ClauseRef, Fact, Rule, Value
from pipeline.checks.models import EvalContext, RawObservation
from pipeline.checks.utils import (
    compute_confidence,
    convert_to_unit,
    dedup_eids,
    extract_context,
    format_location,
    parse_number,
)


def _norm_param_key(raw: Any) -> str:
    return str(raw or "").strip().lower().replace(" ", "_").replace("-", "_")


def _fmt_num(val: float) -> int | float:
    return int(round(val)) if abs(val - round(val)) < 1e-9 else round(val, 4)


def _extract_clause_from_fact(fact: Fact, default_verified: bool) -> ClauseRef:
    code = str(fact.attrs.get("code") or fact.attrs.get("clause_code") or "UNVERIFIED").strip()
    clause = str(fact.attrs.get("clause") or "Unspecified").strip()
    edition = str(fact.attrs.get("edition") or "Unknown").strip()
    verified = bool(fact.attrs.get("verified", default_verified))
    return ClauseRef(code=code, clause=clause, edition=edition, verified=verified)


def _match_ref_fact(
    dpr_fact: Fact,
    ref_facts: list[Fact],
    match_context: list[str],
) -> Fact | None:
    best: Fact | None = None
    best_score = -1

    for rf in ref_facts:
        score = 0
        conflict = False
        for ctx_key in match_context:
            r_val = rf.attrs.get(ctx_key)
            d_val = dpr_fact.attrs.get(ctx_key)
            if r_val is not None and d_val is not None:
                if str(r_val).strip().lower() == str(d_val).strip().lower():
                    score += 2
                else:
                    conflict = True
                    break
            elif r_val is None:
                # Generic reference rule applies if not contradicted
                score += 0
            else:
                # Reference requires specific context that DPR fact doesn't specify -> slight penalty
                score -= 1
        if conflict:
            continue
        if score > best_score:
            best_score = score
            best = rf

    return best


def check_design_param_bound(rule: Rule, ctx: EvalContext) -> list[RawObservation]:
    param_keys = {_norm_param_key(k) for k in rule.params.get("param_keys", [])}
    if not param_keys:
        return []

    bound_type = str(rule.params.get("bound_type", "min")).lower()
    param_label = str(rule.params.get("param_label", "design parameter"))
    canonical_unit = rule.params.get("canonical_unit")
    match_context = list(rule.params.get("match_context", ["road_category", "terrain", "structure_type"]))

    # Collect reference clause_ref facts for this parameter
    ref_facts: list[Fact] = []
    for fact in ctx.facts:
        if ctx.fact_roles.get(fact.id) != "reference":
            continue
        if fact.kind != "clause_ref":
            continue
        p_key = _norm_param_key(fact.attrs.get("param_key") or fact.key)
        if p_key in param_keys:
            ref_facts.append(fact)

    # Collect candidate DPR design_param / dimension facts (non-reference)
    dpr_facts = sorted(
        [
            f
            for f in ctx.facts
            if ctx.fact_roles.get(f.id) != "reference"
            and f.kind in {"design_param", "dimension"}
            and _norm_param_key(f.attrs.get("param_key") or (f.key.split(":", 1)[1] if ":" in f.key else f.key))
            in param_keys
        ],
        key=lambda f: (f.document_id, f.id),
    )

    observations: list[RawObservation] = []

    for df in dpr_facts:
        dpr_val = parse_number(df.value)
        if dpr_val is None:
            ctx.tracker.mark_unchecked_reason(df.id, "parse_failed")
            continue

        ref_fact = _match_ref_fact(df, ref_facts, match_context)
        if ref_fact is None:
            # No reference clause_ref Fact found -> emit nothing, with no default values
            continue

        if bound_type == "min":
            raw_thr = ref_fact.attrs.get("min_value", ref_fact.value)
        else:
            raw_thr = ref_fact.attrs.get("max_value", ref_fact.value)
        threshold = parse_number(raw_thr)
        if threshold is None:
            continue

        ref_unit = ref_fact.unit or ref_fact.attrs.get("unit") or canonical_unit
        ref_eids = dedup_eids(ref_fact.evidence_ids)
        edition_str = str(ref_fact.attrs.get("edition") or "").strip()
        default_ver = bool(edition_str and edition_str.lower() not in {"unknown", "unverified"})
        clause_ref = _extract_clause_from_fact(ref_fact, default_verified=default_ver)

        # Convert DPR value to reference unit if units differ
        dpr_unit = df.unit or canonical_unit
        cmp_val = convert_to_unit(dpr_val, dpr_unit, ref_unit)
        if cmp_val is None:
            ctx.tracker.mark_unchecked_reason(df.id, "parse_failed")
            continue

        ctx.tracker.mark_checked(df.id, rule.id)

        violated = (
            (bound_type == "min" and cmp_val < threshold - 1e-9)
            or (bound_type == "max" and cmp_val > threshold + 1e-9)
        )
        if not violated:
            continue

        d_eids = dedup_eids(df.evidence_ids)
        all_eids = dedup_eids(d_eids + ref_eids)
        loc = format_location(d_eids, ctx.evidence_by_id)
        bound_word = "minimum" if bound_type == "min" else "maximum"
        unit_disp = f" {ref_unit}" if ref_unit else ""
        dpr_unit_disp = f" {dpr_unit}" if dpr_unit else ""

        if clause_ref.verified:
            clause_note = f"per {clause_ref.code} Clause {clause_ref.clause} ({clause_ref.edition})."
        else:
            clause_note = (
                f"per {clause_ref.code} Clause {clause_ref.clause} ({clause_ref.edition}); "
                f"clause to be verified against the current edition."
            )

        observations.append(
            RawObservation(
                rule_id=rule.id,
                category=rule.category.value,
                severity=rule.severity.value,
                title=f"{param_label.title()} fails {bound_word} standard requirement",
                summary=(
                    f"Proposed {param_label} of {_fmt_num(dpr_val)}{dpr_unit_disp} ({loc}) "
                    f"violates the {bound_word} requirement of {_fmt_num(threshold)}{unit_disp} "
                    f"{clause_note}"
                ),
                expected=Value(
                    value=_fmt_num(threshold),
                    unit=ref_unit,
                    evidence_ids=ref_eids or d_eids,
                ),
                found=Value(
                    value=_fmt_num(dpr_val),
                    unit=dpr_unit,
                    evidence_ids=d_eids,
                ),
                evidence_ids=all_eids,
                clause_refs=[clause_ref],
                suggested_action=(
                    f"Revise the {param_label} design to satisfy the {bound_word} value "
                    f"({ _fmt_num(threshold) }{unit_disp}) or record a formal design exception."
                ),
                confidence=compute_confidence(all_eids, ctx.evidence_by_id),
                context=extract_context([df]),
            )
        )

    return observations
