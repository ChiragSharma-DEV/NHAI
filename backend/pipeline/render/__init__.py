from __future__ import annotations

import logging
from pathlib import Path

from PIL import Image

from app.schemas import PageInfo

logger = logging.getLogger(__name__)

_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp"}


def render_pages(path: Path, document_id: str, out_dir: Path, dpi: int = 150) -> list[PageInfo]:
    """Render each page of a document to PNG in out_dir/{page_no}.png and return PageInfo list."""
    path = Path(path)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    ext = path.suffix.lower()

    if ext == ".pdf":
        import pymupdf as fitz

        pages: list[PageInfo] = []
        scale = dpi / 72.0
        matrix = fitz.Matrix(scale, scale)
        with fitz.open(path) as doc:
            for idx, page in enumerate(doc, start=1):
                pix = page.get_pixmap(matrix=matrix, alpha=False)
                out_file = out_dir / f"{idx}.png"
                pix.save(str(out_file))
                pages.append(PageInfo(no=idx, width_px=pix.width, height_px=pix.height))
        logger.debug("Rendered %d pages for %s into %s", len(pages), document_id, out_dir)
        return pages

    if ext in _IMAGE_EXTS:
        with Image.open(path) as img:
            rgb = img.convert("RGB")
            out_file = out_dir / "1.png"
            rgb.save(out_file, format="PNG")
            w, h = rgb.size
        return [PageInfo(no=1, width_px=w, height_px=h)]

    # Non-paginated formats (.xlsx, .dxf, .dwg, etc.) do not produce page PNGs.
    return []
