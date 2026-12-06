"""Document metadata and rendered page image endpoints."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.mappers import row_to_document
from app.models.db import get_db
from app.models.tables import DocumentRow
from app.schemas import Document, ErrorCode

router = APIRouter(prefix="/documents", tags=["documents"])
DbSession = Annotated[Session, Depends(get_db)]


@router.get("/{doc_id}", response_model=Document)
def get_document(doc_id: str, session: DbSession) -> Document:
    """Return document metadata by ID."""
    doc = session.get(DocumentRow, doc_id)
    if doc is None:
        raise AppError(404, ErrorCode.NOT_FOUND, f"Document {doc_id} not found")
    return row_to_document(doc)


@router.get("/{doc_id}/pages/{page_no}.png")
def get_document_page_image(
    doc_id: str,
    page_no: int,
    session: DbSession,
) -> FileResponse:
    """Serve rendered PNG image for a document page."""
    doc = session.get(DocumentRow, doc_id)
    if doc is None:
        raise AppError(404, ErrorCode.NOT_FOUND, f"Document {doc_id} not found")
    if page_no < 1:
        raise AppError(404, ErrorCode.NOT_FOUND, f"Page {page_no} not found")

    pages_dir = get_settings().pages_dir / doc_id
    candidates = [
        pages_dir / f"{page_no}.png",
        pages_dir / f"page_{page_no}.png",
        pages_dir / f"{page_no:03d}.png",
    ]
    for path in candidates:
        if path.is_file():
            return FileResponse(path, media_type="image/png")

    raise AppError(
        404,
        ErrorCode.NOT_FOUND,
        f"Rendered image for document {doc_id} page {page_no} not found",
    )
