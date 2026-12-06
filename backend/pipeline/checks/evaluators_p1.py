from __future__ import annotations

from collections import defaultdict
from typing import Any

from app.schemas import Fact, Rule, Value
from pipeline.checks.models import EvalContext, RawObservation
from pipeline.checks.utils import (
    compute_confidence,
    dedup_eids,
    extract_context,
    format_chainage,
    format_location,
    parse_chainage_m,
    parse_number,
    parse_span_or_dim,
)
from pipeline.graph.builder import (
    EDGE_IN_DRAWING,
    EDGE_IN_SCHEDULE,
    EDGE_IN_TEXT,
    extract_structure_id,
    get_edges_by_relation,
    get_structure_nodes,
    normalize_id,
)


def _norm_stype(raw: Any) -> str:
    if not raw:
        return "structure"
    s = str(raw).strip().lower()
    if s.endswith("s") and len(s) > 3 and not s.endswith("ss"):
        s = s[:-1]
    return s


def _display_count_label(stype: str, count: int) -> str:
    if stype == "structure":
        return "structure" if count == 1 else "structures"
    if count == 1 or stype.endswith("s"):
        return stype
    return f"{stype}s"


def _schedule_anchor_eids(ctx: EvalContext) -> list[str]:
    eids: list[str] = []
    for f in ctx.facts:
        if ctx.fact_roles.get(f.id) == "schedule" and (
            f.attrs.get("schedule_header") or f.kind in {"section", "total"}
        ):
            eids.extend(f.evidence_ids)
    return dedup_eids(eids)


def check_structure_missing_in_drawing(rule: Rule, ctx: EvalContext) -> list[RawObservation]:
    present_roles: set[str] = ctx.graph.graph.get("present_roles", set())
    if "drawing" not in present_roles:
        return []

    observations: list[RawObservation] = []
    for node in get_structure_nodes(ctx.graph):
        edges = get_edges_by_relation(ctx.graph, node)
        sched_edges = edges[EDGE_IN_SCHEDULE]
        draw_edges = edges[EDGE_IN_DRAWING]
        if not sched_edges:
            continue

        sched_fids = [e["fact_id"] for e in sched_edges]
        draw_fids = [e["fact_id"] for e in draw_edges]
        ctx.tracker.mark_many_checked(sched_fids + draw_fids, rule.id)

        if draw_edges:
            continue

        node_data = ctx.graph.nodes[node]
        display_id = node_data.get("display_id", node_data.get("structure_id", node))
        stype = node_data.get("structure_type")
        sched_eids = dedup_eids([eid for e in sched_edges for eid in e.get("evidence_ids", [])])
        sched_facts = [ctx.facts_by_id[fid] for fid in sched_fids if fid in ctx.facts_by_id]
        sched_loc = format_location(sched_eids, ctx.evidence_by_id)
        type_str = f" ({stype})" if stype else ""

        observations.append(
            RawObservation(
                rule_id=rule.id,
                category=rule.category.value,
                severity=rule.severity.value,
                title=f"Structure {display_id} missing from drawings",
                summary=(
                    f"Structure {display_id}{type_str} is listed in the schedule "
                    f"({sched_loc}) but is missing from the drawings."
                ),
                expected=Value(value=display_id, unit=None, evidence_ids=sched_eids),
                found=None,
                evidence_ids=sched_eids,
                clause_refs=[rule.clause_ref],
                suggested_action=(
                    f"Verify with the design consultant and either add {display_id} to the "
                    f"general arrangement drawings or reconcile the structure schedule."
                ),
                confidence=compute_confidence(sched_eids, ctx.evidence_by_id),
                context=extract_context(sched_facts, structure_id=display_id),
            )
        )
    return observations


def check_structure_missing_in_text(rule: Rule, ctx: EvalContext) -> list[RawObservation]:
    present_roles: set[str] = ctx.graph.graph.get("present_roles", set())
    if "text" not in present_roles:
        return []

    observations: list[RawObservation] = []
    for node in get_structure_nodes(ctx.graph):
        edges = get_edges_by_relation(ctx.graph, node)
        sched_edges = edges[EDGE_IN_SCHEDULE]
        text_edges = edges[EDGE_IN_TEXT]
        if not sched_edges:
            continue

        sched_fids = [e["fact_id"] for e in sched_edges]
        text_fids = [e["fact_id"] for e in text_edges]
        ctx.tracker.mark_many_checked(sched_fids + text_fids, rule.id)

        if text_edges:
            continue

        node_data = ctx.graph.nodes[node]
        display_id = node_data.get("display_id", node_data.get("structure_id", node))
        stype = node_data.get("structure_type")
        sched_eids = dedup_eids([eid for e in sched_edges for eid in e.get("evidence_ids", [])])
        sched_facts = [ctx.facts_by_id[fid] for fid in sched_fids if fid in ctx.facts_by_id]
        sched_loc = format_location(sched_eids, ctx.evidence_by_id)
        type_str = f" ({stype})" if stype else ""

        observations.append(
            RawObservation(
                rule_id=rule.id,
                category=rule.category.value,
                severity=rule.severity.value,
                title=f"Structure {display_id} missing from DPR text",
                summary=(
                    f"Structure {display_id}{type_str} is listed in the schedule "
                    f"({sched_loc}) but is missing from the DPR text."
                ),
                expected=Value(value=display_id, unit=None, evidence_ids=sched_eids),
                found=None,
                evidence_ids=sched_eids,
                clause_refs=[rule.clause_ref],
                suggested_action=(
                    f"Verify whether {display_id} is omitted from the DPR narrative chapters "
                    f"and update the report text or schedule accordingly."
                ),
                confidence=compute_confidence(sched_eids, ctx.evidence_by_id),
                context=extract_context(sched_facts, structure_id=display_id),
            )
        )
    return observations


def check_structure_missing_in_schedule(rule: Rule, ctx: EvalContext) -> list[RawObservation]:
    present_roles: set[str] = ctx.graph.graph.get("present_roles", set())
    if "schedule" not in present_roles:
        return []

    anchor_eids = _schedule_anchor_eids(ctx)
    observations: list[RawObservation] = []

    for node in get_structure_nodes(ctx.graph):
        edges = get_edges_by_relation(ctx.graph, node)
        sched_edges = edges[EDGE_IN_SCHEDULE]
        draw_edges = edges[EDGE_IN_DRAWING]
        text_edges = edges[EDGE_IN_TEXT]
        other_edges = draw_edges + text_edges
        if not other_edges:
            continue

        other_fids = [e["fact_id"] for e in other_edges]
        ctx.tracker.mark_many_checked(other_fids, rule.id)
        if sched_edges:
            ctx.tracker.mark_many_checked([e["fact_id"] for e in sched_edges], rule.id)
            continue

        node_data = ctx.graph.nodes[node]
        display_id = node_data.get("display_id", node_data.get("structure_id", node))
        stype = node_data.get("structure_type")
        type_str = f" ({stype})" if stype else ""

        sources: list[str] = []
        if draw_edges:
            sources.append("drawings")
        if text_edges:
            sources.append("DPR text")
        sources_str = " and ".join(sources)

        found_eids = dedup_eids([eid for e in other_edges for eid in e.get("evidence_ids", [])])
        all_eids = dedup_eids(found_eids + anchor_eids)
        found_facts = [ctx.facts_by_id[fid] for fid in other_fids if fid in ctx.facts_by_id]
        found_loc = format_location(found_eids, ctx.evidence_by_id)

        observations.append(
            RawObservation(
                rule_id=rule.id,
                category=rule.category.value,
                severity=rule.severity.value,
                title=f"Structure {display_id} missing from schedule",
                summary=(
                    f"Structure {display_id}{type_str} appears in {sources_str} "
                    f"({found_loc}) but is missing from the schedule."
                ),
                expected=None,
                found=Value(value=display_id, unit=None, evidence_ids=found_eids),
                evidence_ids=all_eids,
                clause_refs=[rule.clause_ref],
                suggested_action=(
                    f"Confirm whether {display_id} is part of the project scope and add it "
                    f"to the technical schedule or remove the reference from {sources_str}."
                ),
                confidence=compute_confidence(found_eids, ctx.evidence_by_id),
                context=extract_context(found_facts, structure_id=display_id),
            )
        )
    return observations


def _extract_chainage_key(fact: Fact) -> tuple[str, tuple[int, int] | int | str] | None:
    if fact.attrs.get("chainage_start") is not None and fact.attrs.get("chainage_end") is not None:
        s = parse_chainage_m(fact.attrs["chainage_start"])
        e = parse_chainage_m(fact.attrs["chainage_end"])
        if s is not None and e is not None:
            return (f"{format_chainage(s)} to {format_chainage(e)}", (s, e))
    if fact.attrs.get("chainage_start_m") is not None and fact.attrs.get("chainage_end_m") is not None:
        s = int(fact.attrs["chainage_start_m"])
        e = int(fact.attrs["chainage_end_m"])
        return (f"{format_chainage(s)} to {format_chainage(e)}", (s, e))
    if fact.attrs.get("chainage_range"):
        rng = str(fact.attrs["chainage_range"]).strip()
        return (rng, rng.lower())
    ch_raw = fact.attrs.get("chainage") or fact.attrs.get("chainage_m")
    if ch_raw is not None:
        ch_m = parse_chainage_m(ch_raw)
        if ch_m is not None:
            label = str(fact.attrs.get("chainage") or format_chainage(ch_m))
            return (label, ch_m)
    return None


def check_count_mismatch(rule: Rule, ctx: EvalContext) -> list[RawObservation]:
    # Group explicit quantity facts by (norm_stype, range_key) and role
    qty_groups: dict[tuple[str, Any], dict[str, list[Fact]]] = defaultdict(lambda: defaultdict(list))
    range_labels: dict[Any, str] = {}

    for fact in ctx.facts:
        if fact.kind != "quantity":
            continue
        role = ctx.fact_roles.get(fact.id, "other")
        if role not in {"schedule", "text"}:
            continue
        ch_info = _extract_chainage_key(fact)
        if ch_info is None:
            continue
        ch_label, ch_key = ch_info
        stype = _norm_stype(fact.attrs.get("structure_type") or fact.key)
        qty_groups[(stype, ch_key)][role].append(fact)
        range_labels[ch_key] = ch_label

    # Also build structure instances by (stype, role) for implicit counting when one side uses quantity and the other lists structures
    struct_by_type_role: dict[tuple[str, str], list[tuple[Fact, int | None]]] = defaultdict(list)
    for fact in ctx.facts:
        if fact.kind != "structure":
            continue
        role = ctx.fact_roles.get(fact.id, "other")
        if role not in {"schedule", "text"}:
            continue
        stype = _norm_stype(fact.attrs.get("structure_type") or fact.attrs.get("type") or "structure")
        ch_m = parse_chainage_m(fact.attrs.get("chainage_m") if fact.attrs.get("chainage_m") is not None else fact.attrs.get("chainage"))
        struct_by_type_role[(stype, role)].append((fact, ch_m))

    observations: list[RawObservation] = []
    compared_keys: set[tuple[str, Any]] = set()

    for (stype, ch_key) in sorted(qty_groups.keys(), key=lambda k: (k[0], str(k[1]))):
        roles = qty_groups[(stype, ch_key)]
        sched_facts = roles.get("schedule", [])
        text_facts = roles.get("text", [])

        if sched_facts and text_facts:
            compared_keys.add((stype, ch_key))
            sf = sched_facts[0]
            tf = text_facts[0]
            s_val = parse_number(sf.value)
            t_val = parse_number(tf.value)
            if s_val is None:
                ctx.tracker.mark_unchecked_reason(sf.id, "parse_failed")
            if t_val is None:
                ctx.tracker.mark_unchecked_reason(tf.id, "parse_failed")
            if s_val is None or t_val is None:
                continue

            ctx.tracker.mark_many_checked([f.id for f in sched_facts + text_facts], rule.id)
            if abs(s_val - t_val) <= 1e-6:
                continue

            s_num: int | float = int(s_val) if float(s_val).is_integer() else s_val
            t_num: int | float = int(t_val) if float(t_val).is_integer() else t_val
            s_eids = dedup_eids([eid for f in sched_facts for eid in f.evidence_ids])
            t_eids = dedup_eids([eid for f in text_facts for eid in f.evidence_ids])
            all_eids = dedup_eids(s_eids + t_eids)
            ch_label = range_labels[ch_key]
            text_loc = format_location(t_eids, ctx.evidence_by_id)
            lbl_s = _display_count_label(stype, int(s_num))

            observations.append(
                RawObservation(
                    rule_id=rule.id,
                    category=rule.category.value,
                    severity=rule.severity.value,
                    title=f"{stype.title()} count mismatch at chainage {ch_label}",
                    summary=(
                        f"Schedule lists {s_num} {lbl_s} for chainage {ch_label}; "
                        f"the DPR text states {t_num} ({text_loc})."
                    ),
                    expected=Value(value=s_num, unit=sf.unit or "nos", evidence_ids=s_eids),
                    found=Value(value=t_num, unit=tf.unit or "nos", evidence_ids=t_eids),
                    evidence_ids=all_eids,
                    clause_refs=[rule.clause_ref],
                    suggested_action=(
                        f"Reconcile the count of {stype}s for chainage {ch_label} between "
                        f"the schedule and the DPR text."
                    ),
                    confidence=compute_confidence(all_eids, ctx.evidence_by_id),
                    context=extract_context(sched_facts + text_facts),
                )
            )
            continue

        # Fallback: one side has explicit quantity for a numeric chainage range, other side lists structure facts in that range
        if isinstance(ch_key, tuple) and len(ch_key) == 2 and (sched_facts or text_facts):
            s_range, e_range = ch_key
            if sched_facts and not text_facts:
                candidates = [f for f, ch in struct_by_type_role.get((stype, "text"), []) if ch is not None and s_range <= ch <= e_range]
                if candidates:
                    compared_keys.add((stype, ch_key))
                    sf = sched_facts[0]
                    s_val = parse_number(sf.value)
                    if s_val is None:
                        ctx.tracker.mark_unchecked_reason(sf.id, "parse_failed")
                        continue
                    t_num = len(candidates)
                    ctx.tracker.mark_many_checked([sf.id] + [c.id for c in candidates], rule.id)
                    if abs(s_val - t_num) > 1e-6:
                        s_num = int(s_val) if float(s_val).is_integer() else s_val
                        s_eids = dedup_eids(sf.evidence_ids)
                        t_eids = dedup_eids([eid for c in candidates for eid in c.evidence_ids])
                        all_eids = dedup_eids(s_eids + t_eids)
                        ch_label = range_labels[ch_key]
                        text_loc = format_location(t_eids, ctx.evidence_by_id)
                        lbl_s = _display_count_label(stype, int(s_num))
                        observations.append(
                            RawObservation(
                                rule_id=rule.id,
                                category=rule.category.value,
                                severity=rule.severity.value,
                                title=f"{stype.title()} count mismatch for chainage {ch_label}",
                                summary=(
                                    f"Schedule lists {s_num} {lbl_s} for chainage {ch_label}; "
                                    f"the DPR text states {t_num} ({text_loc})."
                                ),
                                expected=Value(value=s_num, unit=sf.unit or "nos", evidence_ids=s_eids),
                                found=Value(value=t_num, unit="nos", evidence_ids=t_eids),
                                evidence_ids=all_eids,
                                clause_refs=[rule.clause_ref],
                                suggested_action=(
                                    f"Reconcile the count of {stype}s for chainage {ch_label} between "
                                    f"the schedule and the DPR text."
                                ),
                                confidence=compute_confidence(all_eids, ctx.evidence_by_id),
                                context=extract_context([sf] + candidates),
                            )
                        )
            elif text_facts and not sched_facts:
                candidates = [f for f, ch in struct_by_type_role.get((stype, "schedule"), []) if ch is not None and s_range <= ch <= e_range]
                if candidates:
                    compared_keys.add((stype, ch_key))
                    tf = text_facts[0]
                    t_val = parse_number(tf.value)
                    if t_val is None:
                        ctx.tracker.mark_unchecked_reason(tf.id, "parse_failed")
                        continue
                    s_num = len(candidates)
                    ctx.tracker.mark_many_checked([tf.id] + [c.id for c in candidates], rule.id)
                    if abs(s_num - t_val) > 1e-6:
                        t_num = int(t_val) if float(t_val).is_integer() else t_val
                        s_eids = dedup_eids([eid for c in candidates for eid in c.evidence_ids])
                        t_eids = dedup_eids(tf.evidence_ids)
                        all_eids = dedup_eids(s_eids + t_eids)
                        ch_label = range_labels[ch_key]
                        text_loc = format_location(t_eids, ctx.evidence_by_id)
                        lbl_s = _display_count_label(stype, s_num)
                        observations.append(
                            RawObservation(
                                rule_id=rule.id,
                                category=rule.category.value,
                                severity=rule.severity.value,
                                title=f"{stype.title()} count mismatch for chainage {ch_label}",
                                summary=(
                                    f"Schedule lists {s_num} {lbl_s} for chainage {ch_label}; "
                                    f"the DPR text states {t_num} ({text_loc})."
                                ),
                                expected=Value(value=s_num, unit="nos", evidence_ids=s_eids),
                                found=Value(value=t_num, unit=tf.unit or "nos", evidence_ids=t_eids),
                                evidence_ids=all_eids,
                                clause_refs=[rule.clause_ref],
                                suggested_action=(
                                    f"Reconcile the count of {stype}s for chainage {ch_label} between "
                                    f"the schedule and the DPR text."
                                ),
                                confidence=compute_confidence(all_eids, ctx.evidence_by_id),
                                context=extract_context(candidates + [tf]),
                            )
                        )

    return observations


def _metric_name(fact: Fact) -> str:
    if fact.kind == "span":
        return "span"
    dim = fact.attrs.get("dimension_name") or fact.attrs.get("param")
    if isinstance(dim, str) and dim.strip():
        return dim.strip().lower()
    if ":" in fact.key:
        return fact.key.split(":", 1)[1].strip().lower()
    return fact.key.strip().lower()


def check_span_dimension_mismatch(rule: Rule, ctx: EvalContext) -> list[RawObservation]:
    # Group (norm_sid, metric_name) -> role -> list[Fact]
    grouped: dict[tuple[str, str], dict[str, list[Fact]]] = defaultdict(lambda: defaultdict(list))
    display_ids: dict[str, str] = {}

    for fact in ctx.facts:
        if fact.kind not in {"span", "dimension"}:
            continue
        role = ctx.fact_roles.get(fact.id, "other")
        if role not in {"schedule", "drawing", "text"}:
            continue
        sid = extract_structure_id(fact)
        if not sid:
            continue
        norm_sid = normalize_id(sid)
        if norm_sid not in display_ids or role == "schedule":
            display_ids[norm_sid] = sid
        metric = _metric_name(fact)
        grouped[(norm_sid, metric)][role].append(fact)

    observations: list[RawObservation] = []
    role_priority = ["schedule", "drawing", "text"]

    for (norm_sid, metric) in sorted(grouped.keys()):
        by_role = grouped[(norm_sid, metric)]
        present = [r for r in role_priority if r in by_role]
        if len(present) < 2:
            continue

        all_facts = [f for r in present for f in by_role[r]]
        ctx.tracker.mark_many_checked([f.id for f in all_facts], rule.id)

        anchor_role = present[0]
        anchor_fact = by_role[anchor_role][0]
        a_kind, a_comp, a_disp = parse_span_or_dim(anchor_fact.value, anchor_fact.unit)
        a_eids = dedup_eids(anchor_fact.evidence_ids)
        a_loc = format_location(a_eids, ctx.evidence_by_id)

        for other_role in present[1:]:
            other_fact = by_role[other_role][0]
            o_kind, o_comp, o_disp = parse_span_or_dim(other_fact.value, other_fact.unit)

            matches = False
            if a_kind == o_kind:
                if a_kind == "length_m":
                    matches = abs(float(a_comp) - float(o_comp)) <= 1e-4
                else:
                    matches = a_comp == o_comp
            elif {a_kind, o_kind} == {"multi_span", "length_m"}:
                # Compare 1xL against scalar L
                ms = a_comp if a_kind == "multi_span" else o_comp
                sc = o_comp if a_kind == "multi_span" else a_comp
                if ms[0] == 1 and abs(float(ms[1]) - float(sc)) <= 1e-4:
                    matches = True

            if matches:
                continue

            o_eids = dedup_eids(other_fact.evidence_ids)
            all_eids = dedup_eids(a_eids + o_eids)
            o_loc = format_location(o_eids, ctx.evidence_by_id)
            disp_sid = display_ids[norm_sid]
            anchor_lbl = "DPR text" if anchor_role == "text" else anchor_role
            other_lbl = "DPR text" if other_role == "text" else other_role

            observations.append(
                RawObservation(
                    rule_id=rule.id,
                    category=rule.category.value,
                    severity=rule.severity.value,
                    title=f"{metric.replace('_', ' ').title()} mismatch for {disp_sid}",
                    summary=(
                        f"Structure {disp_sid} has {metric.replace('_', ' ')} {a_disp} in {anchor_lbl} "
                        f"({a_loc}) versus {o_disp} in {other_lbl} ({o_loc})."
                    ),
                    expected=Value(value=anchor_fact.value, unit=anchor_fact.unit, evidence_ids=a_eids),
                    found=Value(value=other_fact.value, unit=other_fact.unit, evidence_ids=o_eids),
                    evidence_ids=all_eids,
                    clause_refs=[rule.clause_ref],
                    suggested_action=(
                        f"Reconcile the {metric.replace('_', ' ')} of {disp_sid} across "
                        f"{anchor_lbl} and {other_lbl} before approval."
                    ),
                    confidence=compute_confidence(all_eids, ctx.evidence_by_id),
                    context=extract_context([anchor_fact, other_fact], structure_id=disp_sid),
                )
            )

    return observations


def check_chainage_mismatch(rule: Rule, ctx: EvalContext) -> list[RawObservation]:
    tolerance_m = float(rule.params.get("tolerance_m", 10))
    tol_disp = int(tolerance_m) if tolerance_m.is_integer() else tolerance_m

    # Map norm_sid -> role -> list[(Fact, meters, display_str)]
    by_sid: dict[str, dict[str, list[tuple[Fact, int, str]]]] = defaultdict(lambda: defaultdict(list))
    display_ids: dict[str, str] = {}

    for fact in ctx.facts:
        role = ctx.fact_roles.get(fact.id, "other")
        if role not in {"schedule", "drawing", "text"}:
            continue
        sid = extract_structure_id(fact)
        if not sid:
            continue
        norm_sid = normalize_id(sid)

        raw_ch: Any = None
        unit: str | None = None
        if fact.kind == "chainage":
            raw_ch = fact.value if fact.value is not None else fact.attrs.get("raw")
            unit = fact.unit
        elif fact.kind == "structure":
            if fact.attrs.get("chainage") is not None:
                raw_ch = fact.attrs["chainage"]
            elif fact.attrs.get("chainage_m") is not None:
                raw_ch = fact.attrs["chainage_m"]
                unit = "m"
        if raw_ch is None:
            continue

        ch_m = parse_chainage_m(raw_ch, unit=unit)
        if ch_m is None:
            ctx.tracker.mark_unchecked_reason(fact.id, "parse_failed")
            continue

        if norm_sid not in display_ids or role == "schedule":
            display_ids[norm_sid] = sid
        disp = str(fact.attrs.get("raw") or (raw_ch if isinstance(raw_ch, str) else format_chainage(ch_m)))
        by_sid[norm_sid][role].append((fact, ch_m, disp))

    observations: list[RawObservation] = []
    role_priority = ["schedule", "drawing", "text"]

    for norm_sid in sorted(by_sid.keys()):
        by_role = by_sid[norm_sid]
        present = [r for r in role_priority if r in by_role]
        if len(present) < 2:
            continue

        all_facts = [item[0] for r in present for item in by_role[r]]
        ctx.tracker.mark_many_checked([f.id for f in all_facts], rule.id)

        anchor_role = present[0]
        a_fact, a_m, a_disp = by_role[anchor_role][0]
        a_eids = dedup_eids(a_fact.evidence_ids)
        a_loc = format_location(a_eids, ctx.evidence_by_id)

        for other_role in present[1:]:
            o_fact, o_m, o_disp = by_role[other_role][0]
            if abs(a_m - o_m) <= tolerance_m:
                continue

            o_eids = dedup_eids(o_fact.evidence_ids)
            all_eids = dedup_eids(a_eids + o_eids)
            o_loc = format_location(o_eids, ctx.evidence_by_id)
            disp_sid = display_ids[norm_sid]
            anchor_lbl = "DPR text" if anchor_role == "text" else anchor_role
            other_lbl = "DPR text" if other_role == "text" else other_role

            observations.append(
                RawObservation(
                    rule_id=rule.id,
                    category=rule.category.value,
                    severity=rule.severity.value,
                    title=f"Chainage mismatch for {disp_sid}",
                    summary=(
                        f"Structure {disp_sid} is at chainage {a_disp} in {anchor_lbl} ({a_loc}) "
                        f"versus {o_disp} in {other_lbl} ({o_loc}), exceeding the project parameter "
                        f"tolerance of {tol_disp} m."
                    ),
                    expected=Value(value=a_disp, unit="m", evidence_ids=a_eids),
                    found=Value(value=o_disp, unit="m", evidence_ids=o_eids),
                    evidence_ids=all_eids,
                    clause_refs=[rule.clause_ref],
                    suggested_action=(
                        f"Verify the alignment chainage of {disp_sid} between {anchor_lbl} and "
                        f"{other_lbl} against the project parameter tolerance ({tol_disp} m)."
                    ),
                    confidence=compute_confidence(all_eids, ctx.evidence_by_id),
                    context=extract_context([a_fact, o_fact], structure_id=disp_sid),
                )
            )

    return observations
