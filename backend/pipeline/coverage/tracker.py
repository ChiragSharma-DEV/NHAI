from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from typing import Literal

from app.schemas import CoverageSummary, CoverageUnit, DocumentCoverage, Evidence, Fact
from pipeline.graph.builder import infer_doc_role_for_fact

UncheckedReason = Literal[
    "unreadable_scan",
    "no_applicable_rule",
    "parse_failed",
    "out_of_scope",
]
UnitKind = Literal[
    "schedule_row",
    "chainage",
    "boq_line",
    "drawing_label",
    "section",
]

_KIND_ORDER = {
    "section": 0,
    "schedule_row": 1,
    "boq_line": 2,
    "drawing_label": 3,
    "chainage": 4,
}


@dataclass
class CoverageTracker:
    checked_rules: dict[str, set[str]] = field(default_factory=lambda: defaultdict(set))
    unchecked_reasons: dict[str, UncheckedReason] = field(default_factory=dict)

    def mark_checked(self, fact_id: str, rule_id: str) -> None:
        if fact_id:
            self.checked_rules[fact_id].add(rule_id)

    def mark_many_checked(self, fact_ids: list[str] | set[str], rule_id: str) -> None:
        for fid in fact_ids:
            self.mark_checked(fid, rule_id)

    def mark_unchecked_reason(self, fact_id: str, reason: UncheckedReason) -> None:
        if fact_id and fact_id not in self.unchecked_reasons:
            self.unchecked_reasons[fact_id] = reason


@dataclass
class _PendingUnit:
    document_id: str
    kind: UnitKind
    ref: str
    fact_ids: list[str]
    page: int
    row: int
    forced_reason: UncheckedReason | None = None


def _evidence_meta(fact: Fact, evidence_by_id: dict[str, Evidence]) -> tuple[int, str | None, int | None, bool, bool]:
    page = 0
    table_id: str | None = None
    row: int | None = None
    unreadable = bool(fact.attrs.get("unreadable_scan"))
    parse_failed = bool(fact.attrs.get("parse_failed"))
    for eid in fact.evidence_ids:
        ev = evidence_by_id.get(eid)
        if ev is None:
            continue
        if page == 0:
            page = ev.page
        if table_id is None and ev.table_id is not None:
            table_id = ev.table_id
        if row is None and ev.row is not None:
            row = ev.row
        if ev.attrs.get("unreadable_scan"):
            unreadable = True
        if ev.attrs.get("parse_failed"):
            parse_failed = True
    return page, table_id, row, unreadable, parse_failed


def _infer_orphan_kind(ev: Evidence) -> UnitKind:
    explicit = ev.attrs.get("unit_kind")
    if explicit in _KIND_ORDER:
        return explicit  # type: ignore[return-value]
    dk = str(ev.attrs.get("doc_kind") or ev.attrs.get("source_role") or "").lower()
    if dk == "boq" or ev.source == "xlsx":
        return "boq_line"
    if dk == "drawing" or ev.source == "dxf":
        return "drawing_label"
    if dk == "schedule" or ev.source == "table":
        return "schedule_row"
    return "section"


def build_coverage_units(
    facts: list[Fact],
    evidence_by_id: dict[str, Evidence],
    run_id: str,
    tracker: CoverageTracker,
) -> list[CoverageUnit]:
    """Emit deterministic CoverageUnits for every checkable unit across documents."""
    pending: list[_PendingUnit] = []
    schedule_row_groups: dict[tuple[str, str, int], _PendingUnit] = {}
    referenced_eids: set[str] = set()

    for fact in facts:
        referenced_eids.update(fact.evidence_ids)
        role = infer_doc_role_for_fact(fact, evidence_by_id)
        page, table_id, row, unreadable, parse_failed = _evidence_meta(fact, evidence_by_id)

        forced_reason: UncheckedReason | None = None
        if unreadable:
            forced_reason = "unreadable_scan"
        elif parse_failed:
            forced_reason = "parse_failed"
        elif fact.attrs.get("out_of_scope"):
            forced_reason = "out_of_scope"

        if fact.kind == "chainage":
            val_label = fact.attrs.get("raw") or fact.value or fact.key
            pending.append(
                _PendingUnit(
                    document_id=fact.document_id,
                    kind="chainage",
                    ref=f"chainage:{val_label} ({fact.id})",
                    fact_ids=[fact.id],
                    page=page,
                    row=row if row is not None else -1,
                    forced_reason=forced_reason,
                )
            )
            continue

        if fact.kind == "boq_line":
            code = fact.attrs.get("item_code") or fact.key
            pending.append(
                _PendingUnit(
                    document_id=fact.document_id,
                    kind="boq_line",
                    ref=f"boq:{code} ({fact.id})",
                    fact_ids=[fact.id],
                    page=page,
                    row=row if row is not None else -1,
                    forced_reason=forced_reason,
                )
            )
            continue

        if fact.kind == "section":
            sec_name = fact.attrs.get("section_name") or fact.value or fact.key
            pending.append(
                _PendingUnit(
                    document_id=fact.document_id,
                    kind="section",
                    ref=f"section:{sec_name} ({fact.id})",
                    fact_ids=[fact.id],
                    page=page,
                    row=row if row is not None else -1,
                    forced_reason=forced_reason,
                )
            )
            continue

        if role == "schedule" and fact.kind in {"structure", "quantity", "span", "dimension", "total"}:
            if table_id is not None and row is not None:
                grp_key = (fact.document_id, table_id, row)
                if grp_key not in schedule_row_groups:
                    sid = fact.attrs.get("structure_id") or fact.key
                    unit = _PendingUnit(
                        document_id=fact.document_id,
                        kind="schedule_row",
                        ref=f"schedule:{table_id}:row:{row} ({sid})",
                        fact_ids=[fact.id],
                        page=page,
                        row=row,
                        forced_reason=forced_reason,
                    )
                    schedule_row_groups[grp_key] = unit
                    pending.append(unit)
                else:
                    grp = schedule_row_groups[grp_key]
                    grp.fact_ids.append(fact.id)
                    if forced_reason and grp.forced_reason is None:
                        grp.forced_reason = forced_reason
            else:
                sid = fact.attrs.get("structure_id") or fact.key
                pending.append(
                    _PendingUnit(
                        document_id=fact.document_id,
                        kind="schedule_row",
                        ref=f"schedule:{sid} ({fact.id})",
                        fact_ids=[fact.id],
                        page=page,
                        row=row if row is not None else -1,
                        forced_reason=forced_reason,
                    )
                )
            continue

        if role == "drawing" and fact.kind in {"structure", "span", "dimension", "unit", "design_param", "quantity"}:
            label = fact.attrs.get("structure_id") or fact.key
            pending.append(
                _PendingUnit(
                    document_id=fact.document_id,
                    kind="drawing_label",
                    ref=f"drawing:{label} ({fact.id})",
                    fact_ids=[fact.id],
                    page=page,
                    row=row if row is not None else -1,
                    forced_reason=forced_reason,
                )
            )
            continue

    # Emit CoverageUnits for orphan unreadable/parse_failed/out_of_scope evidence with no facts
    for eid in sorted(evidence_by_id.keys()):
        if eid in referenced_eids:
            continue
        ev = evidence_by_id[eid]
        orphan_reason: UncheckedReason | None = None
        if ev.attrs.get("unreadable_scan"):
            orphan_reason = "unreadable_scan"
        elif ev.attrs.get("parse_failed"):
            orphan_reason = "parse_failed"
        elif ev.attrs.get("out_of_scope"):
            orphan_reason = "out_of_scope"
        if orphan_reason is not None:
            pending.append(
                _PendingUnit(
                    document_id=ev.document_id,
                    kind=_infer_orphan_kind(ev),
                    ref=f"evidence:{ev.id}:p{ev.page}",
                    fact_ids=[],
                    page=ev.page,
                    row=ev.row if ev.row is not None else -1,
                    forced_reason=orphan_reason,
                )
            )

    # Group per document_id and sort deterministically to emit CU-<doc_id>-<5 digits>
    by_doc: dict[str, list[_PendingUnit]] = defaultdict(list)
    for item in pending:
        by_doc[item.document_id].append(item)

    units: list[CoverageUnit] = []
    for doc_id in sorted(by_doc.keys()):
        doc_items = sorted(
            by_doc[doc_id],
            key=lambda u: (_KIND_ORDER.get(u.kind, 99), u.page, u.row, u.ref),
        )
        for idx, item in enumerate(doc_items, start=1):
            applied: set[str] = set()
            for fid in item.fact_ids:
                applied.update(tracker.checked_rules.get(fid, ()))
            rules_applied = sorted(applied)

            reason: UncheckedReason | None = None
            if item.forced_reason in {"unreadable_scan", "out_of_scope"}:
                checked = False
                reason = item.forced_reason
                rules_applied = []
            elif rules_applied:
                checked = True
            else:
                checked = False
                reason = item.forced_reason
                if reason is None:
                    for fid in item.fact_ids:
                        if fid in tracker.unchecked_reasons:
                            reason = tracker.unchecked_reasons[fid]
                            break
                if reason is None:
                    reason = "no_applicable_rule"

            units.append(
                CoverageUnit(
                    id=f"CU-{doc_id}-{idx:05d}",
                    run_id=run_id,
                    document_id=doc_id,
                    kind=item.kind,
                    ref=item.ref,
                    checked=checked,
                    rules_applied=rules_applied,
                    unchecked_reason=reason,
                )
            )

    return units


def summarize_coverage(
    units: list[CoverageUnit],
    filenames_by_doc: dict[str, str] | None = None,
) -> CoverageSummary:
    """Compute a CoverageSummary with per-document checked + unchecked == total."""
    filenames_by_doc = filenames_by_doc or {}
    by_doc: dict[str, list[CoverageUnit]] = defaultdict(list)
    for u in units:
        by_doc[u.document_id].append(u)

    doc_coverages: list[DocumentCoverage] = []
    for doc_id in sorted(by_doc.keys()):
        doc_units = by_doc[doc_id]
        doc_total = len(doc_units)
        doc_checked = sum(1 for u in doc_units if u.checked)
        pct = round((doc_checked / doc_total) * 100.0, 2) if doc_total else 0.0
        doc_coverages.append(
            DocumentCoverage(
                document_id=doc_id,
                filename=filenames_by_doc.get(doc_id, doc_id),
                total=doc_total,
                checked=doc_checked,
                percent=pct,
            )
        )

    total = len(units)
    checked = sum(1 for u in units if u.checked)
    percent = round((checked / total) * 100.0, 2) if total else 0.0
    unchecked = [u for u in units if not u.checked]
    return CoverageSummary(
        total=total,
        checked=checked,
        percent=percent,
        by_document=doc_coverages,
        unchecked=unchecked,
    )
