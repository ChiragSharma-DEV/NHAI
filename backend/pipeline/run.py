"""Pipeline orchestrator for processing a DPR review run."""

from __future__ import annotations

import importlib
import logging
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from sqlalchemy import delete, select

from app.core.config import BACKEND_ROOT, get_settings
from app.core.ids import now_iso
from app.core.mappers import row_to_document
from app.models.db import session_scope
from app.models.tables import (
    CoverageUnitRow,
    DocumentRow,
    EvidenceRow,
    FactRow,
    ObservationRow,
    RunRow,
)
from app.schemas import (
    ChecksResult,
    DocKind,
    DocStatus,
    Evidence,
    Fact,
    Observation,
    RunStatus,
    Severity,
    SeverityCounts,
)

logger = logging.getLogger(__name__)


def _load_stage_fn(module_name: str, attr_name: str) -> Callable[..., Any]:
    """Load a pipeline stage function or raise NotImplementedError if absent."""
    if module_name in sys.modules:
        mod = sys.modules[module_name]
    else:
        try:
            mod = importlib.import_module(module_name)
        except ModuleNotFoundError as exc:
            if exc.name == module_name or (exc.name and module_name.startswith(f"{exc.name}.")):
                raise NotImplementedError(f"{module_name}.{attr_name} is not implemented") from exc
            raise
    fn = getattr(mod, attr_name, None)
    if fn is None:
        raise NotImplementedError(f"{module_name}.{attr_name} is not implemented")
    return fn


def _update_run_progress(
    run_id: str,
    stage: str,
    percent: int,
    warnings: list[str] | None = None,
    settings: Any = None,
) -> None:
    with session_scope(settings) as session:
        run = session.get(RunRow, run_id)
        if run is None:
            return
        run.progress = {"stage": stage, "percent": percent}
        if warnings is not None:
            run.warnings = list(warnings)


def _mark_doc_failed(doc_id: str, error_msg: str, settings: Any = None) -> None:
    with session_scope(settings) as session:
        doc = session.get(DocumentRow, doc_id)
        if doc is not None:
            doc.status = DocStatus.failed.value
            doc.error = error_msg


def _add_warning_once(warnings: list[str], message: str) -> None:
    if message not in warnings:
        warnings.append(message)


def process_run(run_id: str) -> None:
    """Execute ingest -> render -> extract -> check -> explain -> persist for a run."""
    settings = get_settings()
    warnings: list[str] = []

    try:
        with session_scope(settings) as session:
            run = session.get(RunRow, run_id)
            if run is None:
                logger.warning("process_run called for missing run_id=%s", run_id)
                return

            run.status = RunStatus.processing.value
            run.progress = {"stage": "ingest", "percent": 5}
            run.warnings = []
            run.error = None
            run.finished_at = None

            session.execute(delete(EvidenceRow).where(EvidenceRow.run_id == run_id))
            session.execute(delete(FactRow).where(FactRow.run_id == run_id))
            session.execute(delete(ObservationRow).where(ObservationRow.run_id == run_id))
            session.execute(delete(CoverageUnitRow).where(CoverageUnitRow.run_id == run_id))

            doc_rows = (
                session.execute(
                    select(DocumentRow).where(DocumentRow.run_id == run_id)
                )
                .scalars()
                .all()
            )
            docs_meta: list[tuple[str, Path, DocKind]] = []
            for doc in doc_rows:
                doc.status = DocStatus.parsing.value
                doc.error = None
                docs_meta.append((doc.id, Path(doc.file_path), DocKind(doc.kind)))

        failed_docs: set[str] = set()

        # Stage 1: ingest
        _update_run_progress(run_id, "ingest", 10, warnings, settings)
        try:
            classify_fn = _load_stage_fn("pipeline.ingest", "classify")
        except NotImplementedError as exc:
            _add_warning_once(warnings, f"ingest stage skipped: {exc}")
            classify_fn = None

        updated_docs_meta: list[tuple[str, Path, DocKind]] = []
        for doc_id, file_path, doc_kind in docs_meta:
            try:
                if not file_path.exists():
                    raise FileNotFoundError(f"Uploaded file missing: {file_path.name}")
                if classify_fn is not None and doc_kind == DocKind.other:
                    new_kind = classify_fn(file_path)
                    doc_kind = DocKind(new_kind)
                    with session_scope(settings) as session:
                        doc = session.get(DocumentRow, doc_id)
                        if doc is not None:
                            doc.kind = doc_kind.value
            except NotImplementedError as exc:
                _add_warning_once(warnings, f"ingest stage skipped: {exc}")
            except Exception as exc:
                logger.exception("ingest failed for doc=%s", doc_id)
                failed_docs.add(doc_id)
                _mark_doc_failed(doc_id, str(exc), settings)
            updated_docs_meta.append((doc_id, file_path, doc_kind))
        docs_meta = updated_docs_meta

        # Stage 2: render
        _update_run_progress(run_id, "render", 25, warnings, settings)
        try:
            render_fn = _load_stage_fn("pipeline.render", "render_pages")
        except NotImplementedError as exc:
            _add_warning_once(warnings, f"render stage skipped: {exc}")
            render_fn = None

        if render_fn is not None:
            for doc_id, file_path, _kind in docs_meta:
                if doc_id in failed_docs:
                    continue
                try:
                    out_dir = settings.pages_dir / doc_id
                    out_dir.mkdir(parents=True, exist_ok=True)
                    pages = render_fn(file_path, doc_id, out_dir, dpi=150)
                    with session_scope(settings) as session:
                        doc = session.get(DocumentRow, doc_id)
                        if doc is not None:
                            doc.pages = [p.model_dump(mode="json") for p in pages]
                            doc.page_count = len(pages)
                except NotImplementedError as exc:
                    _add_warning_once(warnings, f"render stage skipped: {exc}")
                    break
                except Exception as exc:
                    logger.exception("render failed for doc=%s", doc_id)
                    failed_docs.add(doc_id)
                    _mark_doc_failed(doc_id, str(exc), settings)

        # Stage 3: extract
        _update_run_progress(run_id, "extract", 45, warnings, settings)
        all_facts: list[Fact] = []
        all_evidence: list[Evidence] = []
        try:
            extract_fn = _load_stage_fn("pipeline.extract", "extract_document")
        except NotImplementedError as exc:
            _add_warning_once(warnings, f"extract stage skipped: {exc}")
            extract_fn = None

        if extract_fn is not None:
            for doc_id, file_path, doc_kind in docs_meta:
                if doc_id in failed_docs:
                    continue
                try:
                    facts, evidence = extract_fn(file_path, doc_id, doc_kind)
                    all_facts.extend(facts)
                    all_evidence.extend(evidence)
                    with session_scope(settings) as session:
                        doc = session.get(DocumentRow, doc_id)
                        if doc is not None:
                            doc.status = DocStatus.ready.value
                except NotImplementedError as exc:
                    _add_warning_once(warnings, f"extract stage skipped: {exc}")
                    break
                except Exception as exc:
                    logger.exception("extract failed for doc=%s", doc_id)
                    failed_docs.add(doc_id)
                    _mark_doc_failed(doc_id, str(exc), settings)

        # Stage 4: check
        _update_run_progress(run_id, "check", 65, warnings, settings)
        evidence_by_id = {ev.id: ev for ev in all_evidence}
        rules_dir = BACKEND_ROOT / "pipeline" / "rules" / "definitions"
        observations: list[Observation] = []
        coverage_units = []

        try:
            run_all_fn = _load_stage_fn("pipeline.checks", "run_all")
            checks_result: ChecksResult = run_all_fn(
                all_facts,
                evidence_by_id,
                rules_dir,
                run_id,
            )
            observations = list(checks_result.observations)
            coverage_units = list(checks_result.coverage_units)
        except NotImplementedError as exc:
            _add_warning_once(warnings, f"check stage skipped: {exc}")
        except Exception as exc:
            logger.exception("check stage failed for run=%s", run_id)
            _add_warning_once(warnings, f"check stage failed: {exc}")

        # Stage 5: explain
        _update_run_progress(run_id, "explain", 80, warnings, settings)
        facts_by_id = {fact.id: fact for fact in all_facts}
        try:
            enrich_fn = _load_stage_fn("pipeline.explain", "enrich")
        except NotImplementedError as exc:
            _add_warning_once(warnings, f"explain stage skipped: {exc}")
            enrich_fn = None

        if enrich_fn is not None and observations:
            for idx, obs in enumerate(observations):
                try:
                    observations[idx] = enrich_fn(obs, facts_by_id, evidence_by_id)
                except NotImplementedError as exc:
                    _add_warning_once(warnings, f"explain stage skipped: {exc}")
                    break
                except Exception as exc:
                    logger.exception("explain failed for obs=%s", obs.id)
                    _add_warning_once(warnings, f"explain failed for {obs.id}: {exc}")

        # Stage 6: persist
        _update_run_progress(run_id, "persist", 95, warnings, settings)
        with session_scope(settings) as session:
            for ev in all_evidence:
                session.add(
                    EvidenceRow(
                        id=ev.id,
                        run_id=run_id,
                        document_id=ev.document_id,
                        page=ev.page,
                        bbox=ev.bbox,
                        table_id=ev.table_id,
                        row=ev.row,
                        raw_text=ev.raw_text,
                        source=ev.source,
                        attrs=ev.attrs,
                    )
                )

            for fact in all_facts:
                session.add(
                    FactRow(
                        id=fact.id,
                        run_id=run_id,
                        document_id=fact.document_id,
                        kind=fact.kind,
                        key=fact.key,
                        value=fact.value,
                        unit=fact.unit,
                        attrs=fact.attrs,
                        evidence_ids=fact.evidence_ids,
                    )
                )

            counts = SeverityCounts()
            for obs in observations:
                if obs.severity == Severity.critical:
                    counts.critical += 1
                elif obs.severity == Severity.major:
                    counts.major += 1
                elif obs.severity == Severity.minor:
                    counts.minor += 1
                elif obs.severity == Severity.advisory:
                    counts.advisory += 1

                session.add(
                    ObservationRow(
                        id=obs.id,
                        run_id=run_id,
                        rule_id=obs.rule_id,
                        category=obs.category.value,
                        severity=obs.severity.value,
                        title=obs.title,
                        summary=obs.summary,
                        expected=obs.expected.model_dump(mode="json") if obs.expected else None,
                        found=obs.found.model_dump(mode="json") if obs.found else None,
                        evidence_ids=obs.evidence_ids,
                        clause_refs=[c.model_dump(mode="json") for c in obs.clause_refs],
                        suggested_action=obs.suggested_action,
                        confidence=obs.confidence,
                        context=obs.context.model_dump(mode="json"),
                        status=obs.status.value,
                        ai_generated=True,
                        decision=obs.decision.model_dump(mode="json") if obs.decision else None,
                        created_at=obs.created_at,
                    )
                )

            for cu in coverage_units:
                session.add(
                    CoverageUnitRow(
                        id=cu.id,
                        run_id=run_id,
                        document_id=cu.document_id,
                        kind=cu.kind,
                        ref=cu.ref,
                        checked=cu.checked,
                        rules_applied=cu.rules_applied,
                        unchecked_reason=cu.unchecked_reason,
                    )
                )

            doc_rows = (
                session.execute(select(DocumentRow).where(DocumentRow.run_id == run_id))
                .scalars()
                .all()
            )
            any_rendered = any(row_to_document(d).page_count > 0 for d in doc_rows)
            any_doc_ready = any(d.status == DocStatus.ready.value for d in doc_rows)
            for doc in doc_rows:
                if doc.id not in failed_docs and doc.status == DocStatus.parsing.value:
                    if doc.page_count > 0:
                        doc.status = DocStatus.ready.value
                    else:
                        doc.status = DocStatus.uploaded.value

            has_output = bool(
                all_evidence
                or all_facts
                or observations
                or coverage_units
                or any_rendered
                or any_doc_ready
            )

            run = session.get(RunRow, run_id)
            if run is not None:
                run.counts = counts.model_dump(mode="json")
                if coverage_units:
                    checked_count = sum(1 for cu in coverage_units if cu.checked)
                    run.coverage_percent = round((checked_count / len(coverage_units)) * 100.0, 2)
                else:
                    run.coverage_percent = None
                run.warnings = list(warnings)
                run.progress = {"stage": "persist", "percent": 100}
                run.finished_at = now_iso()
                if has_output:
                    run.status = RunStatus.ready.value
                    run.error = None
                else:
                    run.status = RunStatus.failed.value
                    run.error = "No pipeline output produced"

    except Exception as exc:
        logger.exception("Unexpected error in process_run(%s)", run_id)
        with session_scope(settings) as session:
            run = session.get(RunRow, run_id)
            if run is not None:
                run.status = RunStatus.failed.value
                run.warnings = list(warnings)
                run.error = str(exc)
                run.finished_at = now_iso()
    finally:
        with session_scope(settings) as session:
            run = session.get(RunRow, run_id)
            if run is not None and run.status == RunStatus.processing.value:
                run.status = RunStatus.failed.value
                run.error = run.error or "Run did not reach terminal state"
                run.finished_at = run.finished_at or now_iso()
