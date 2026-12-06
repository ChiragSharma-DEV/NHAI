from __future__ import annotations

from app.schemas import ClauseRef, Fact, Rule, Value
from pipeline.checks.models import EvalContext, RawObservation
from pipeline.checks.utils import (
    compute_confidence,
    dedup_eids,
    extract_context,
    extract_edition_year,
    format_location,
    normalize_code_name,
)


def _clause_fields(fact: Fact) -> tuple[str, str, str]:
    code = str(fact.attrs.get("code") or fact.key or "").strip()
    clause = str(fact.attrs.get("clause") or "General").strip()
    edition = str(fact.attrs.get("edition") or fact.value or "").strip()
    return code, clause, edition


def check_code_edition_drift(rule: Rule, ctx: EvalContext) -> list[RawObservation]:
    newest_by_code: dict[str, tuple[int, str, list[str]]] = {}

    for fact in ctx.facts:
        if fact.kind != "clause_ref" or ctx.fact_roles.get(fact.id) != "reference":
            continue
        code, _, edition = _clause_fields(fact)
        if not code:
            continue
        year = extract_edition_year(edition)
        if year is None:
            continue
        norm_code = normalize_code_name(code)
        eids = dedup_eids(fact.evidence_ids)
        if norm_code not in newest_by_code or year > newest_by_code[norm_code][0]:
            newest_by_code[norm_code] = (year, edition, eids)
        elif year == newest_by_code[norm_code][0]:
            merged = dedup_eids(newest_by_code[norm_code][2] + eids)
            newest_by_code[norm_code] = (year, newest_by_code[norm_code][1], merged)

    if not newest_by_code:
        return []

    cited_facts = sorted(
        [
            f
            for f in ctx.facts
            if f.kind == "clause_ref" and ctx.fact_roles.get(f.id) != "reference"
        ],
        key=lambda f: (f.document_id, f.id),
    )

    observations: list[RawObservation] = []
    for fact in cited_facts:
        code, clause, edition = _clause_fields(fact)
        if not code:
            continue
        year = extract_edition_year(edition)
        if year is None:
            continue
        norm_code = normalize_code_name(code)
        if norm_code not in newest_by_code:
            continue

        newest_year, newest_edition, ref_eids = newest_by_code[norm_code]
        if year >= newest_year:
            continue

        c_eids = dedup_eids(fact.evidence_ids)
        all_eids = dedup_eids(c_eids + ref_eids)
        loc = format_location(c_eids, ctx.evidence_by_id)

        observations.append(
            RawObservation(
                rule_id=rule.id,
                category=rule.category.value,
                severity=rule.severity.value,
                title=f"Superseded standard edition cited: {code} ({edition})",
                summary=(
                    f"Cited standard {code} edition {edition} ({loc}) is older than "
                    f"edition {newest_edition} in the reference pack."
                ),
                expected=Value(
                    value=newest_edition,
                    unit=None,
                    evidence_ids=ref_eids or c_eids,
                ),
                found=Value(
                    value=edition,
                    unit=None,
                    evidence_ids=c_eids,
                ),
                evidence_ids=all_eids,
                clause_refs=[
                    ClauseRef(
                        code=code,
                        clause=clause,
                        edition=edition,
                        verified=True,
                    )
                ],
                suggested_action=(
                    f"Verify design compliance against the latest {code} edition "
                    f"({newest_edition}) in the reference pack and update citations."
                ),
                confidence=compute_confidence(all_eids, ctx.evidence_by_id),
                context=extract_context([fact]),
            )
        )

    return observations
