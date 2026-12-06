"""Run, upload, processing, facts, reconciliation, coverage, and export endpoints."""

from __future__ import annotations

import hashlib
import importlib
import sys
import threading
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

import app.core.config as app_config
from app.core.config import (
    ALLOWED_EXTENSIONS,
    MAX_UPLOAD_BYTES,
    OUT_OF_SCOPE_EXTENSIONS,
    ensure_storage_dirs,
)
from app.core.errors import AppError
from app.core.ids import new_doc_id, new_run_id, now_iso
from app.core.mappers import (
    compute_coverage_summary,
    compute_reconciliation,
    row_to_document,
    row_to_evidence,
    row_to_fact,
    row_to_observation,
    row_to_run,
)
from app.models.db import get_db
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
    CoverageSummary,
    CreateRunRequest,
    DocKind,
    DocStatus,
    Document,
    ErrorCode,
    Fact,
    Observation,
    ObsStatus,
    Progress,
    ReconRow,
    Run,
    RunStatus,
    Severity,
    SeverityCounts,
)
from pipeline.precedent import count_precedents_for_observations
from pipeline.run import process_run

router = APIRouter(prefix="/runs", tags=["runs"])

UPLOAD_CHUNK_SIZE = 1024 * 1024
MAX_FACTS_RETURNED = 5000
_DEFAULT_MAX_UPLOAD_BYTES = MAX_UPLOAD_BYTES


DbSession = Annotated[Session, Depends(get_db)]


def _get_run_or_404(session: Session, run_id: str) -> RunRow:
    run = session.get(RunRow, run_id)
    if run is None:
        raise AppError(404, ErrorCode.NOT_FOUND, f"Run {run_id} not found")
    return run


def _import_optional_module(module_name: str) -> object | None:
    if module_name in sys.modules:
        return sys.modules[module_name]
    try:
        return importlib.import_module(module_name)
    except ModuleNotFoundError as exc:
        if exc.name == module_name or (exc.name and module_name.startswith(f"{exc.name}.")):
            return None
        raise


def _classify_uploaded_file(path: Path) -> DocKind:
    mod = _import_optional_module("pipeline.ingest")
    if mod is None:
        return DocKind.other
    classify_fn = getattr(mod, "classify", None)
    if classify_fn is None:
        return DocKind.other
    try:
        return DocKind(classify_fn(path))
    except NotImplementedError:
        return DocKind.other


@router.post("", response_model=Run, status_code=201)
def create_run(
    body: CreateRunRequest,
    session: DbSession,
) -> Run:
    """Create a new DPR review run."""
    name = body.name.strip()
    if not name:
        raise AppError(400, ErrorCode.VALIDATION, "Run name must not be empty")

    run_row = RunRow(
        id=new_run_id(),
        name=name,
        status=RunStatus.created.value,
        progress=Progress(stage="created", percent=0).model_dump(mode="json"),
        document_count=0,
        counts=SeverityCounts().model_dump(mode="json"),
        coverage_percent=None,
        warnings=[],
        error=None,
        created_at=now_iso(),
        finished_at=None,
    )
    session.add(run_row)
    session.commit()
    session.refresh(run_row)
    return row_to_run(run_row)


@router.get("", response_model=list[Run])
def list_runs(session: DbSession) -> list[Run]:
    """List all review runs ordered newest first."""
    rows = (
        session.execute(select(RunRow).order_by(RunRow.created_at.desc()))
        .scalars()
        .all()
    )
    return [row_to_run(r) for r in rows]


@router.get("/{run_id}", response_model=Run)
def get_run(run_id: str, session: DbSession) -> Run:
    """Fetch a single run by ID."""
    return row_to_run(_get_run_or_404(session, run_id))


@router.post("/{run_id}/documents", response_model=list[Document], status_code=201)
async def upload_documents(
    run_id: str,
    session: DbSession,
    files: Annotated[list[UploadFile] | None, File()] = None,
    files_bracket: Annotated[list[UploadFile] | None, File(alias="files[]")] = None,
    kind: Annotated[DocKind | None, Form()] = None,
) -> list[Document]:
    """Upload one or more DPR documents to a run."""
    run = _get_run_or_404(session, run_id)

    uploads = [*(files or []), *(files_bracket or [])]
    if not uploads:
        raise AppError(400, ErrorCode.VALIDATION, "At least one file is required")

    for upload in uploads:
        safe_name = Path(upload.filename or "").name
        if not safe_name:
            raise AppError(400, ErrorCode.VALIDATION, "Uploaded file must have a filename")
        ext = Path(safe_name).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise AppError(
                400,
                ErrorCode.VALIDATION,
                f"Unsupported file extension '{ext}' for file '{safe_name}'",
                {"allowed_extensions": sorted(ALLOWED_EXTENSIONS)},
            )

    cfg = ensure_storage_dirs()
    run_upload_dir = cfg.uploads_dir / run_id
    run_upload_dir.mkdir(parents=True, exist_ok=True)
    effective_max_bytes = (
        MAX_UPLOAD_BYTES
        if MAX_UPLOAD_BYTES != _DEFAULT_MAX_UPLOAD_BYTES
        else app_config.MAX_UPLOAD_BYTES
    )

    written_paths: list[Path] = []
    created_docs: list[DocumentRow] = []

    try:
        for upload in uploads:
            doc_id = new_doc_id()
            safe_name = Path(upload.filename or "").name
            ext = Path(safe_name).suffix.lower()
            is_out_of_scope = ext in OUT_OF_SCOPE_EXTENSIONS
            dest_path = run_upload_dir / f"{doc_id}_{safe_name}"
            written_paths.append(dest_path)

            digest = hashlib.sha256()
            size_bytes = 0

            with dest_path.open("wb") as out_file:
                while True:
                    chunk = await upload.read(UPLOAD_CHUNK_SIZE)
                    if not chunk:
                        break
                    size_bytes += len(chunk)
                    if size_bytes > effective_max_bytes:
                        await upload.close()
                        raise AppError(
                            413,
                            ErrorCode.PAYLOAD_TOO_LARGE,
                            f"File '{safe_name}' exceeds maximum size of {effective_max_bytes} bytes",
                            {"max_bytes": effective_max_bytes},
                        )
                    digest.update(chunk)
                    out_file.write(chunk)

            await upload.close()
            if is_out_of_scope:
                resolved_kind = kind if kind is not None else DocKind.other
                doc_status = DocStatus.uploaded.value
                doc_error: str | None = "out_of_scope"
            else:
                resolved_kind = kind if kind is not None else _classify_uploaded_file(dest_path)
                doc_status = DocStatus.uploaded.value
                doc_error = None

            doc_row = DocumentRow(
                id=doc_id,
                run_id=run_id,
                filename=safe_name,
                kind=resolved_kind.value,
                sha256=digest.hexdigest(),
                size_bytes=size_bytes,
                page_count=0,
                status=doc_status,
                pages=[],
                error=doc_error,
                file_path=str(dest_path),
            )
            created_docs.append(doc_row)
            session.add(doc_row)

        run.document_count += len(created_docs)
        session.commit()
    except Exception:
        session.rollback()
        for path in written_paths:
            if path.exists():
                path.unlink(missing_ok=True)
        raise

    return [row_to_document(doc) for doc in created_docs]


@router.get("/{run_id}/documents", response_model=list[Document])
def list_run_documents(run_id: str, session: DbSession) -> list[Document]:
    """List all documents uploaded to a run."""
    _get_run_or_404(session, run_id)
    rows = (
        session.execute(select(DocumentRow).where(DocumentRow.run_id == run_id))
        .scalars()
        .all()
    )
    return [row_to_document(doc) for doc in rows]


@router.post("/{run_id}/process", response_model=Run, status_code=202)
def start_run_processing(
    run_id: str,
    session: DbSession,
) -> Run:
    """Start pipeline processing for a run in a background thread."""
    run = _get_run_or_404(session, run_id)
    if run.status == RunStatus.processing.value:
        raise AppError(409, ErrorCode.CONFLICT, f"Run {run_id} is already processing")

    run.status = RunStatus.processing.value
    run.progress = Progress(stage="ingest", percent=0).model_dump(mode="json")
    run.error = None
    run.finished_at = None
    session.commit()
    session.refresh(run)

    worker = threading.Thread(target=process_run, args=(run_id,), daemon=True)
    worker.start()

    return row_to_run(run)


@router.get("/{run_id}/observations", response_model=list[Observation])
def list_run_observations(
    run_id: str,
    session: DbSession,
    severity: Annotated[Severity | None, Query()] = None,
    status: Annotated[ObsStatus | None, Query()] = None,
    category: Annotated[Category | None, Query()] = None,
    document_id: Annotated[str | None, Query()] = None,
) -> list[Observation]:
    """List observations for a run with optional filters and precedent counts."""
    _get_run_or_404(session, run_id)

    stmt = select(ObservationRow).where(ObservationRow.run_id == run_id)
    if severity is not None:
        stmt = stmt.where(ObservationRow.severity == severity.value)
    if status is not None:
        stmt = stmt.where(ObservationRow.status == status.value)
    if category is not None:
        stmt = stmt.where(ObservationRow.category == category.value)
    stmt = stmt.order_by(ObservationRow.id.asc())

    rows = list(session.execute(stmt).scalars().all())

    if document_id is not None:
        doc_ev_ids = set(
            session.execute(
                select(EvidenceRow.id).where(
                    EvidenceRow.run_id == run_id,
                    EvidenceRow.document_id == document_id,
                )
            )
            .scalars()
            .all()
        )
        rows = [r for r in rows if any(eid in doc_ev_ids for eid in (r.evidence_ids or []))]

    prec_counts = count_precedents_for_observations(session, rows)
    return [row_to_observation(r, precedent_count=prec_counts.get(r.id, 0)) for r in rows]


@router.get("/{run_id}/facts", response_model=list[Fact])
def list_run_facts(
    run_id: str,
    session: DbSession,
    document_id: Annotated[str | None, Query()] = None,
    kind: Annotated[str | None, Query()] = None,
) -> list[Fact]:
    """List extracted facts for a run (capped at 5000 rows)."""
    _get_run_or_404(session, run_id)

    stmt = select(FactRow).where(FactRow.run_id == run_id)
    if document_id is not None:
        stmt = stmt.where(FactRow.document_id == document_id)
    if kind is not None:
        stmt = stmt.where(FactRow.kind == kind)
    stmt = stmt.order_by(FactRow.id.asc()).limit(MAX_FACTS_RETURNED)

    rows = session.execute(stmt).scalars().all()
    return [row_to_fact(r) for r in rows]


@router.get("/{run_id}/reconciliation", response_model=list[ReconRow])
def get_run_reconciliation(
    run_id: str,
    session: DbSession,
) -> list[ReconRow]:
    """Return cross-document reconciliation matrix rows for a run."""
    _get_run_or_404(session, run_id)
    doc_rows = (
        session.execute(select(DocumentRow).where(DocumentRow.run_id == run_id))
        .scalars()
        .all()
    )
    fact_rows = (
        session.execute(select(FactRow).where(FactRow.run_id == run_id))
        .scalars()
        .all()
    )
    return compute_reconciliation(list(fact_rows), list(doc_rows))


@router.get("/{run_id}/coverage", response_model=CoverageSummary)
def get_run_coverage(
    run_id: str,
    session: DbSession,
) -> CoverageSummary:
    """Return coverage certificate summary for a run."""
    _get_run_or_404(session, run_id)
    doc_rows = (
        session.execute(select(DocumentRow).where(DocumentRow.run_id == run_id))
        .scalars()
        .all()
    )
    cu_rows = (
        session.execute(select(CoverageUnitRow).where(CoverageUnitRow.run_id == run_id))
        .scalars()
        .all()
    )
    return compute_coverage_summary(list(doc_rows), list(cu_rows))


@router.get("/{run_id}/export")
def export_run_annexure(
    run_id: str,
    fmt: Annotated[Literal["pdf", "xlsx"], Query(alias="format")],
    session: DbSession,
) -> Response:
    """Export review annexure in PDF or XLSX format."""
    run_row = _get_run_or_404(session, run_id)
    run_schema = row_to_run(run_row)

    doc_rows = (
        session.execute(select(DocumentRow).where(DocumentRow.run_id == run_id))
        .scalars()
        .all()
    )
    obs_rows = list(
        session.execute(
            select(ObservationRow)
            .where(ObservationRow.run_id == run_id)
            .order_by(ObservationRow.id.asc())
        )
        .scalars()
        .all()
    )
    prec_counts = count_precedents_for_observations(session, obs_rows)
    obs_schemas = [
        row_to_observation(o, precedent_count=prec_counts.get(o.id, 0)) for o in obs_rows
    ]

    cu_rows = (
        session.execute(select(CoverageUnitRow).where(CoverageUnitRow.run_id == run_id))
        .scalars()
        .all()
    )
    coverage_summary = compute_coverage_summary(list(doc_rows), list(cu_rows))

    ev_rows = (
        session.execute(select(EvidenceRow).where(EvidenceRow.run_id == run_id))
        .scalars()
        .all()
    )
    evidence_by_id = {ev.id: row_to_evidence(ev) for ev in ev_rows}

    mod = _import_optional_module("pipeline.report")
    if mod is None:
        raise AppError(501, ErrorCode.NOT_IMPLEMENTED, "Report exporter is not implemented yet")
    build_fn = getattr(mod, "build_annexure", None)
    if build_fn is None:
        raise AppError(501, ErrorCode.NOT_IMPLEMENTED, "Report exporter is not implemented yet")

    try:
        content: bytes = build_fn(run_schema, obs_schemas, coverage_summary, evidence_by_id, fmt)
    except NotImplementedError as exc:
        raise AppError(501, ErrorCode.NOT_IMPLEMENTED, str(exc) or "Not implemented") from exc

    media_type = (
        "application/pdf"
        if fmt == "pdf"
        else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    short_id = run_id.removeprefix("RUN-")
    filename = f"DPR_review_{short_id}.{fmt}"
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
