from __future__ import annotations

from collections import defaultdict

from app.schemas import Fact, Rule, Value
from pipeline.checks.models import EvalContext, RawObservation
from pipeline.checks.utils import (
    compute_confidence,
    convert_to_unit,
    dedup_eids,
    extract_context,
    format_location,
    normalize_unit_str,
    parse_number,
)
from pipeline.graph.builder import normalize_id


def _fmt_num(val: float) -> int | float:
    return int(round(val)) if abs(val - round(val)) < 1e-9 else round(val, 2)


def _boq_item_code(fact: Fact) -> str:
    raw = fact.attrs.get("item_code") or fact.key
    return str(raw).strip()


def _boq_amount(fact: Fact) -> float | None:
    raw = fact.value if fact.value is not None else fact.attrs.get("amount")
    return parse_number(raw)


def _fact_table_id(fact: Fact, evidence_by_id: dict[str, object]) -> str | None:
    tid = fact.attrs.get("table_id")
    if tid is not None and str(tid).strip():
        return str(tid).strip()
    for eid in fact.evidence_ids:
        ev = evidence_by_id.get(eid)
        ev_tid = getattr(ev, "table_id", None)
        if ev_tid is not None and str(ev_tid).strip():
            return str(ev_tid).strip()
    return None


def check_boq_line_arithmetic(rule: Rule, ctx: EvalContext) -> list[RawObservation]:
    rel_tol = float(rule.params.get("rel_tolerance", 0.005))
    abs_tol = float(rule.params.get("abs_tolerance_rs", 1.0))
    rel_pct = _fmt_num(rel_tol * 100.0)
    abs_tol_disp = _fmt_num(abs_tol)

    observations: list[RawObservation] = []
    boq_facts = sorted(
        [f for f in ctx.facts if f.kind == "boq_line"],
        key=lambda f: (f.document_id, _boq_item_code(f), f.id),
    )

    for fact in boq_facts:
        qty = parse_number(fact.attrs.get("quantity"))
        rate = parse_number(fact.attrs.get("rate"))
        amt = _boq_amount(fact)
        if qty is None or rate is None or amt is None:
            ctx.tracker.mark_unchecked_reason(fact.id, "parse_failed")
            continue

        ctx.tracker.mark_checked(fact.id, rule.id)
        expected_amt = qty * rate
        tol = max(abs(expected_amt) * rel_tol, abs_tol)
        if abs(amt - expected_amt) <= tol:
            continue

        item_code = _boq_item_code(fact)
        eids = dedup_eids(fact.evidence_ids)
        loc = format_location(eids, ctx.evidence_by_id)
        unit_lbl = fact.attrs.get("unit") or ""
        unit_suffix = f" {unit_lbl}" if unit_lbl else ""
        currency = fact.unit or "INR"

        observations.append(
            RawObservation(
                rule_id=rule.id,
                category=rule.category.value,
                severity=rule.severity.value,
                title=f"BOQ arithmetic mismatch on item {item_code}",
                summary=(
                    f"BOQ item {item_code} ({loc}) states amount {_fmt_num(amt)} for quantity "
                    f"{_fmt_num(qty)}{unit_suffix} at rate {_fmt_num(rate)}, differing from "
                    f"quantity x rate beyond the {rel_pct}% or Rs {abs_tol_disp} tolerance."
                ),
                expected=Value(value=round(expected_amt, 2), unit=currency, evidence_ids=eids),
                found=Value(value=round(amt, 2), unit=currency, evidence_ids=eids),
                evidence_ids=eids,
                clause_refs=[rule.clause_ref],
                suggested_action=(
                    f"Recalculate amount for BOQ item {item_code} and correct the rate, "
                    f"quantity, or extended amount."
                ),
                confidence=compute_confidence(eids, ctx.evidence_by_id),
                context=extract_context([fact]),
            )
        )

    return observations


def check_boq_total(rule: Rule, ctx: EvalContext) -> list[RawObservation]:
    abs_tol = float(rule.params.get("abs_tolerance_rs", 1.0))
    abs_tol_disp = _fmt_num(abs_tol)

    total_facts = sorted(
        [
            f
            for f in ctx.facts
            if f.kind == "total"
            and (
                ctx.fact_roles.get(f.id) == "boq"
                or str(f.attrs.get("total_type", "")).lower() == "boq"
            )
        ],
        key=lambda f: (f.document_id, f.id),
    )
    if not total_facts:
        return []

    lines_by_doc: dict[str, list[Fact]] = defaultdict(list)
    for f in ctx.facts:
        if f.kind == "boq_line":
            lines_by_doc[f.document_id].append(f)

    observations: list[RawObservation] = []
    for tf in total_facts:
        stated = parse_number(tf.value)
        if stated is None:
            ctx.tracker.mark_unchecked_reason(tf.id, "parse_failed")
            continue

        table_filter = _fact_table_id(tf, ctx.evidence_by_id)
        doc_lines = lines_by_doc.get(tf.document_id, [])
        if table_filter is not None:
            doc_lines = [
                f
                for f in doc_lines
                if _fact_table_id(f, ctx.evidence_by_id) == table_filter
            ]
        if not doc_lines:
            continue

        valid_amounts: list[float] = []
        valid_lines: list[Fact] = []
        for lf in doc_lines:
            amt = _boq_amount(lf)
            if amt is not None:
                valid_amounts.append(amt)
                valid_lines.append(lf)

        if not valid_lines:
            continue

        ctx.tracker.mark_checked(tf.id, rule.id)
        ctx.tracker.mark_many_checked([f.id for f in valid_lines], rule.id)

        computed_sum = sum(valid_amounts)
        if abs(computed_sum - stated) <= abs_tol:
            continue

        t_eids = dedup_eids(tf.evidence_ids)
        l_eids = dedup_eids([eid for f in valid_lines for eid in f.evidence_ids])
        all_eids = dedup_eids(t_eids + l_eids)
        loc = format_location(t_eids, ctx.evidence_by_id)
        currency = tf.unit or "INR"

        observations.append(
            RawObservation(
                rule_id=rule.id,
                category=rule.category.value,
                severity=rule.severity.value,
                title="BOQ stated total does not match sum of line amounts",
                summary=(
                    f"Stated BOQ total {_fmt_num(stated)} ({loc}) does not equal the sum of "
                    f"BOQ line amounts within the Rs {abs_tol_disp} tolerance."
                ),
                expected=Value(value=round(computed_sum, 2), unit=currency, evidence_ids=l_eids),
                found=Value(value=round(stated, 2), unit=currency, evidence_ids=t_eids),
                evidence_ids=all_eids,
                clause_refs=[rule.clause_ref],
                suggested_action=(
                    "Verify the BOQ summary rollup and update either the line amounts or "
                    "the stated BOQ grand total."
                ),
                confidence=compute_confidence(all_eids, ctx.evidence_by_id),
                context=extract_context([tf] + valid_lines),
            )
        )

    return observations


def check_boq_duplicate_codes(rule: Rule, ctx: EvalContext) -> list[RawObservation]:
    by_code: dict[str, list[Fact]] = defaultdict(list)
    for f in ctx.facts:
        if f.kind != "boq_line":
            continue
        if f.attrs.get("out_of_scope") or f.attrs.get("unreadable_scan") or f.attrs.get("parse_failed"):
            continue
        code = _boq_item_code(f)
        if not code:
            continue
        if parse_number(f.attrs.get("quantity")) is None:
            ctx.tracker.mark_unchecked_reason(f.id, "parse_failed")
            continue
        ctx.tracker.mark_checked(f.id, rule.id)
        by_code[normalize_id(code)].append(f)

    observations: list[RawObservation] = []
    for norm_code in sorted(by_code.keys()):
        group = sorted(by_code[norm_code], key=lambda f: (f.document_id, f.id))
        if len(group) < 2:
            continue

        anchor = group[0]
        q_anchor = parse_number(anchor.attrs.get("quantity"))
        u_anchor = normalize_unit_str(anchor.attrs.get("unit"))
        if q_anchor is None:
            continue

        a_eids = dedup_eids(anchor.evidence_ids)
        a_loc = format_location(a_eids, ctx.evidence_by_id)
        disp_code = _boq_item_code(anchor)

        for dup in group[1:]:
            q_dup = parse_number(dup.attrs.get("quantity"))
            u_dup = normalize_unit_str(dup.attrs.get("unit"))
            if q_dup is None:
                continue

            same_qty = False
            if u_anchor == u_dup or u_anchor is None or u_dup is None:
                same_qty = abs(q_anchor - q_dup) <= 1e-6
            else:
                conv = convert_to_unit(q_dup, u_dup, u_anchor)
                if conv is not None:
                    same_qty = abs(q_anchor - conv) <= 1e-6

            if same_qty:
                continue

            d_eids = dedup_eids(dup.evidence_ids)
            all_eids = dedup_eids(a_eids + d_eids)
            d_loc = format_location(d_eids, ctx.evidence_by_id)

            observations.append(
                RawObservation(
                    rule_id=rule.id,
                    category=rule.category.value,
                    severity=rule.severity.value,
                    title=f"Duplicate BOQ item code {disp_code} with conflicting quantities",
                    summary=(
                        f"BOQ item code {disp_code} appears with quantity {_fmt_num(q_anchor)} "
                        f"({a_loc}) and again with quantity {_fmt_num(q_dup)} ({d_loc})."
                    ),
                    expected=Value(
                        value=_fmt_num(q_anchor),
                        unit=anchor.attrs.get("unit"),
                        evidence_ids=a_eids,
                    ),
                    found=Value(
                        value=_fmt_num(q_dup),
                        unit=dup.attrs.get("unit"),
                        evidence_ids=d_eids,
                    ),
                    evidence_ids=all_eids,
                    clause_refs=[rule.clause_ref],
                    suggested_action=(
                        f"Consolidate or uniquely number duplicate BOQ item {disp_code} and "
                        f"confirm the correct project quantity."
                    ),
                    confidence=compute_confidence(all_eids, ctx.evidence_by_id),
                    context=extract_context([anchor, dup]),
                )
            )

    return observations


def check_schedule_total(rule: Rule, ctx: EvalContext) -> list[RawObservation]:
    abs_tol = float(rule.params.get("abs_tolerance", 0.01))
    abs_tol_disp = _fmt_num(abs_tol)

    total_facts = sorted(
        [
            f
            for f in ctx.facts
            if f.kind == "total" and ctx.fact_roles.get(f.id) == "schedule"
        ],
        key=lambda f: (f.document_id, f.id),
    )
    if not total_facts:
        return []

    sched_facts_by_doc: dict[str, list[Fact]] = defaultdict(list)
    for f in ctx.facts:
        if ctx.fact_roles.get(f.id) == "schedule" and f.kind in {"quantity", "structure"}:
            sched_facts_by_doc[f.document_id].append(f)

    observations: list[RawObservation] = []
    for tf in total_facts:
        stated = parse_number(tf.value)
        if stated is None:
            ctx.tracker.mark_unchecked_reason(tf.id, "parse_failed")
            continue

        group_filter = tf.attrs.get("structure_type") or tf.attrs.get("group")
        doc_rows = sched_facts_by_doc.get(tf.document_id, [])

        # Prefer explicit quantity facts if present for the matching group; otherwise count/sum structure rows
        qty_rows = [
            f
            for f in doc_rows
            if f.kind == "quantity"
            and (
                group_filter is None
                or str(f.attrs.get("structure_type") or f.attrs.get("group") or f.key).lower()
                == str(group_filter).lower()
            )
        ]
        struct_rows = [
            f
            for f in doc_rows
            if f.kind == "structure"
            and (
                group_filter is None
                or str(f.attrs.get("structure_type") or f.attrs.get("group") or "").lower()
                == str(group_filter).lower()
            )
        ]

        target_rows = qty_rows if qty_rows else struct_rows
        if not target_rows:
            continue

        row_vals: list[float] = []
        valid_rows: list[Fact] = []
        for rf in target_rows:
            if rf.kind == "quantity":
                v = parse_number(rf.value)
            else:
                q_attr = rf.attrs.get("quantity")
                v = parse_number(q_attr) if q_attr is not None else 1.0
            if v is not None:
                row_vals.append(v)
                valid_rows.append(rf)

        if not valid_rows:
            continue

        ctx.tracker.mark_checked(tf.id, rule.id)
        ctx.tracker.mark_many_checked([f.id for f in valid_rows], rule.id)

        computed_sum = sum(row_vals)
        if abs(computed_sum - stated) <= abs_tol:
            continue

        t_eids = dedup_eids(tf.evidence_ids)
        r_eids = dedup_eids([eid for f in valid_rows for eid in f.evidence_ids])
        all_eids = dedup_eids(t_eids + r_eids)
        loc = format_location(t_eids, ctx.evidence_by_id)
        grp_lbl = f" for {group_filter}" if group_filter else ""

        observations.append(
            RawObservation(
                rule_id=rule.id,
                category=rule.category.value,
                severity=rule.severity.value,
                title=f"Schedule total mismatch{grp_lbl}",
                summary=(
                    f"Stated schedule total {_fmt_num(stated)}{grp_lbl} ({loc}) does not match "
                    f"the sum of schedule row quantities within tolerance {abs_tol_disp}."
                ),
                expected=Value(
                    value=_fmt_num(computed_sum),
                    unit=tf.unit or "nos",
                    evidence_ids=r_eids,
                ),
                found=Value(
                    value=_fmt_num(stated),
                    unit=tf.unit or "nos",
                    evidence_ids=t_eids,
                ),
                evidence_ids=all_eids,
                clause_refs=[rule.clause_ref],
                suggested_action=(
                    f"Reconcile the schedule row quantities{grp_lbl} against the stated "
                    f"schedule total."
                ),
                confidence=compute_confidence(all_eids, ctx.evidence_by_id),
                context=extract_context([tf] + valid_rows),
            )
        )

    return observations
