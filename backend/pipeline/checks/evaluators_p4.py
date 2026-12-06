from __future__ import annotations

from app.schemas import Fact, Rule, Value
from pipeline.checks.models import EvalContext, RawObservation
from pipeline.checks.utils import (
    compute_confidence,
    dedup_eids,
    extract_context,
    format_location,
    normalize_section_name,
)


def _section_label(fact: Fact) -> str:
    raw = fact.attrs.get("section_name") or fact.attrs.get("title") or fact.value or fact.key
    return str(raw).strip()


def _is_toc_fact(fact: Fact) -> bool:
    return bool(
        fact.attrs.get("in_toc")
        or str(fact.attrs.get("source_role", "")).lower() == "toc"
        or fact.key.strip().lower().startswith("toc:")
    )


def _eval_sections(rule: Rule, ctx: EvalContext, check_optional: bool) -> list[RawObservation]:
    ref_sections: list[Fact] = []
    toc_sections: list[Fact] = []
    body_sections: list[Fact] = []

    for fact in ctx.facts:
        if fact.kind != "section":
            continue
        role = ctx.fact_roles.get(fact.id, "other")
        if role == "reference":
            is_opt = bool(fact.attrs.get("optional", False))
            if is_opt == check_optional:
                ref_sections.append(fact)
        elif _is_toc_fact(fact):
            if not check_optional:
                toc_sections.append(fact)
        else:
            if (
                not fact.attrs.get("missing_in_body", False)
                and fact.attrs.get("present", True) is not False
                and str(fact.value or "").strip().lower() != "missing"
            ):
                body_sections.append(fact)

    if not ref_sections and not toc_sections:
        return []

    ctx.tracker.mark_many_checked(
        [f.id for f in ref_sections + toc_sections + body_sections],
        rule.id,
    )

    present_norm = {normalize_section_name(_section_label(f)) for f in body_sections}
    present_norm.discard("")

    toc_anchor_eids = dedup_eids([eid for f in toc_sections for eid in f.evidence_ids])

    # Deduplicate expected sections by normalized name (preferring TOC entry if both TOC and ref define it)
    expected_by_norm: dict[str, tuple[Fact, str]] = {}
    for rf in sorted(ref_sections, key=lambda f: (f.document_id, f.id)):
        lbl = _section_label(rf)
        norm = normalize_section_name(lbl)
        if norm and norm not in expected_by_norm:
            expected_by_norm[norm] = (rf, "reference")

    for tf in sorted(toc_sections, key=lambda f: (f.document_id, f.id)):
        lbl = _section_label(tf)
        norm = normalize_section_name(lbl)
        if norm:
            expected_by_norm[norm] = (tf, "toc")

    observations: list[RawObservation] = []
    for norm in sorted(expected_by_norm.keys()):
        src_fact, src_kind = expected_by_norm[norm]
        explicitly_missing = bool(src_fact.attrs.get("missing_in_body", False))
        if norm in present_norm and not explicitly_missing:
            continue

        lbl = _section_label(src_fact)
        src_eids = dedup_eids(src_fact.evidence_ids)
        # Cite TOC evidence where available, plus reference evidence if from reference pack
        cited_eids = dedup_eids((toc_anchor_eids if src_kind == "reference" and toc_anchor_eids else []) + src_eids)
        loc_eids = src_eids if src_kind == "toc" else (toc_anchor_eids or src_eids)
        loc = format_location(loc_eids, ctx.evidence_by_id)
        src_desc = "the DPR table of contents" if src_kind == "toc" else "the reference specification"
        req_word = "Optional" if check_optional else "Required"

        observations.append(
            RawObservation(
                rule_id=rule.id,
                category=rule.category.value,
                severity=rule.severity.value,
                title=f"{req_word} DPR section missing: {lbl}",
                summary=(
                    f"{req_word} DPR section '{lbl}' listed in {src_desc} ({loc}) "
                    f"is missing from the DPR body."
                ),
                expected=Value(value=lbl, unit=None, evidence_ids=src_eids),
                found=None,
                evidence_ids=cited_eids,
                clause_refs=[rule.clause_ref],
                suggested_action=(
                    f"Include the '{lbl}' section in the DPR report or document why it is "
                    f"not applicable to this project."
                ),
                confidence=compute_confidence(cited_eids, ctx.evidence_by_id),
                context=extract_context([src_fact]),
            )
        )

    return observations


def check_required_sections(rule: Rule, ctx: EvalContext) -> list[RawObservation]:
    return _eval_sections(rule, ctx, check_optional=False)


def check_optional_sections(rule: Rule, ctx: EvalContext) -> list[RawObservation]:
    return _eval_sections(rule, ctx, check_optional=True)
