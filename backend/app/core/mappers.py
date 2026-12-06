"""ORM-to-schema mapping and aggregate computation helpers."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any

from app.core.config import OUT_OF_SCOPE_EXTENSIONS
from app.models.tables import (
    CoverageUnitRow,
    DocumentRow,
    EvidenceRow,
    FactRow,
    ObservationRow,
    RunRow,
)
from app.schemas import (
    Category,
    ClauseRef,
    CoverageSummary,
    CoverageUnit,
    Decision,
    DocKind,
    DocStatus,
    Document,
    DocumentCoverage,
    Evidence,
    Fact,
    Observation,
    ObservationContext,
    ObsStatus,
    PageInfo,
    Progress,
    ReconRow,
    ReconValue,
    Run,
    RunStatus,
    Severity,
    SeverityCounts,
    Value,
)


def row_to_run(row: RunRow) -> Run:
    """Convert RunRow ORM model to Run schema."""
    return Run(
        id=row.id,
        name=row.name,
        status=RunStatus(row.status),
        progress=Progress.model_validate(row.progress),
        document_count=row.document_count,
        counts=SeverityCounts.model_validate(row.counts),
        coverage_percent=row.coverage_percent,
        warnings=list(row.warnings or []),
        error=row.error,
        created_at=row.created_at,
        finished_at=row.finished_at,
    )


def row_to_document(row: DocumentRow) -> Document:
    """Convert DocumentRow ORM model to Document schema."""
    return Document(
        id=row.id,
        run_id=row.run_id,
        filename=row.filename,
        kind=DocKind(row.kind),
        sha256=row.sha256,
        size_bytes=row.size_bytes,
        page_count=row.page_count,
        status=DocStatus(row.status),
        pages=[PageInfo.model_validate(p) for p in (row.pages or [])],
        error=row.error,
    )


def row_to_evidence(row: EvidenceRow) -> Evidence:
    """Convert EvidenceRow ORM model to Evidence schema."""
    return Evidence(
        id=row.id,
        document_id=row.document_id,
        page=row.page,
        bbox=list(row.bbox) if row.bbox is not None else None,
        table_id=row.table_id,
        row=row.row,
        raw_text=row.raw_text,
        source=row.source,  # type: ignore[arg-type]
        attrs=dict(row.attrs or {}),
    )


def row_to_fact(row: FactRow) -> Fact:
    """Convert FactRow ORM model to Fact schema."""
    return Fact(
        id=row.id,
        document_id=row.document_id,
        kind=row.kind,  # type: ignore[arg-type]
        key=row.key,
        value=row.value,
        unit=row.unit,
        attrs=dict(row.attrs or {}),
        evidence_ids=list(row.evidence_ids or []),
    )


def row_to_observation(row: ObservationRow, precedent_count: int = 0) -> Observation:
    """Convert ObservationRow ORM model to Observation schema."""
    return Observation(
        id=row.id,
        run_id=row.run_id,
        rule_id=row.rule_id,
        category=Category(row.category),
        severity=Severity(row.severity),
        title=row.title,
        summary=row.summary,
        expected=Value.model_validate(row.expected) if row.expected is not None else None,
        found=Value.model_validate(row.found) if row.found is not None else None,
        evidence_ids=list(row.evidence_ids or []),
        clause_refs=[ClauseRef.model_validate(c) for c in (row.clause_refs or [])],
        suggested_action=row.suggested_action,
        confidence=row.confidence,  # type: ignore[arg-type]
        context=ObservationContext.model_validate(row.context or {}),
        status=ObsStatus(row.status),
        ai_generated=row.ai_generated,
        decision=Decision.model_validate(row.decision) if row.decision is not None else None,
        precedent_count=precedent_count,
        created_at=row.created_at,
    )


def row_to_coverage_unit(row: CoverageUnitRow) -> CoverageUnit:
    """Convert CoverageUnitRow ORM model to CoverageUnit schema."""
    return CoverageUnit(
        id=row.id,
        run_id=row.run_id,
        document_id=row.document_id,
        kind=row.kind,  # type: ignore[arg-type]
        ref=row.ref,
        checked=row.checked,
        rules_applied=list(row.rules_applied or []),
        unchecked_reason=row.unchecked_reason,  # type: ignore[arg-type]
    )


def _is_out_of_scope_doc(doc: DocumentRow) -> bool:
    ext = Path(doc.filename).suffix.lower()
    return ext in OUT_OF_SCOPE_EXTENSIONS or doc.error == "out_of_scope"


def compute_coverage_summary(
    documents: list[DocumentRow],
    units: list[CoverageUnitRow],
) -> CoverageSummary:
    """Build CoverageSummary across all documents and coverage units of a run."""
    units_by_doc: dict[str, list[CoverageUnit]] = defaultdict(list)
    for unit in units:
        units_by_doc[unit.document_id].append(row_to_coverage_unit(unit))

    for doc in documents:
        if _is_out_of_scope_doc(doc) and not units_by_doc.get(doc.id):
            units_by_doc[doc.id].append(
                CoverageUnit(
                    id=f"CU-{doc.id}-00001",
                    run_id=doc.run_id,
                    document_id=doc.id,
                    kind="section",
                    ref=doc.filename,
                    checked=False,
                    rules_applied=[],
                    unchecked_reason="out_of_scope",
                )
            )

    all_units: list[CoverageUnit] = []
    by_document: list[DocumentCoverage] = []
    for doc in documents:
        doc_units = units_by_doc.get(doc.id, [])
        all_units.extend(doc_units)
        doc_total = len(doc_units)
        doc_checked = sum(1 for u in doc_units if u.checked)
        doc_pct = round((doc_checked / doc_total) * 100.0, 2) if doc_total > 0 else 0.0
        by_document.append(
            DocumentCoverage(
                document_id=doc.id,
                filename=doc.filename,
                total=doc_total,
                checked=doc_checked,
                percent=doc_pct,
            )
        )

    for doc_id, doc_units in units_by_doc.items():
        if all(doc.id != doc_id for doc in documents):
            all_units.extend(doc_units)

    total = len(all_units)
    checked = sum(1 for u in all_units if u.checked)
    percent = round((checked / total) * 100.0, 2) if total > 0 else 0.0
    unchecked = [u for u in all_units if not u.checked]
    return CoverageSummary(
        total=total,
        checked=checked,
        percent=percent,
        by_document=by_document,
        unchecked=unchecked,
    )


def _norm_recon_value(val: Any) -> Any:
    if val is None:
        return None
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return round(float(val), 6)
    return str(val).strip().lower()


def compute_reconciliation(
    facts: list[FactRow],
    documents: list[DocumentRow],
) -> list[ReconRow]:
    """Group extracted facts by (kind, key) across documents into reconciliation rows."""
    comparable_doc_count = sum(1 for d in documents if d.kind != DocKind.reference.value)
    if comparable_doc_count == 0:
        comparable_doc_count = len(documents)

    grouped: dict[tuple[str, str], list[FactRow]] = defaultdict(list)
    for fact in facts:
        if fact.kind in {"section", "clause_ref"}:
            continue
        grouped[(fact.kind, fact.key)].append(fact)

    rows: list[ReconRow] = []
    for (kind, key) in sorted(grouped.keys()):
        group = grouped[(kind, key)]
        values = [
            ReconValue(
                document_id=f.document_id,
                value=f.value,
                evidence_id=f.evidence_ids[0] if f.evidence_ids else None,
            )
            for f in group
        ]
        distinct_docs = {f.document_id for f in group}
        norm_values = {_norm_recon_value(f.value) for f in group if f.value is not None}

        if len(norm_values) > 1:
            status = "mismatch"
        elif (
            comparable_doc_count > 1
            and len(distinct_docs) < 2
            or any(f.value is None for f in group)
        ):
            status = "missing_in_source"
        else:
            status = "match"

        rows.append(
            ReconRow(
                key=key,
                kind=kind,
                status=status,  # type: ignore[arg-type]
                values=values,
            )
        )
    return rows
