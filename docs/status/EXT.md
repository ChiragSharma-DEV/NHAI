# EXT Agent Status Report

## What Works

Implemented all owned extraction-pipeline modules following `CONTRACT.md` sections 3 and 5:

1. **Normalization (`backend/pipeline/normalize/__init__.py`)**
   - `parse_chainage(s: str) -> int | None`: Parses `KM 12+450`, `Ch. 0+000`, `12+450`, `12+450m`, `Km 12.450`, `12.45 km`, `KM 12`, `Ch 450 m`, etc. into integer metres.
   - `parse_indian_number(s: str) -> float | None`: Parses Indian comma grouping (`2,00,000`, `12,34,567.89`), currency/suffix formatting (`Rs. 1,50,000/-`, `₹ 75,000`, `(50,000)`), and magnitude multipliers (`Cr`/`Crore`, `Lac`/`Lakh`, `K`/`Thousand`, `Mn`/`Million`, `Bn`/`Billion`) using exact `Decimal` arithmetic.
   - `normalize_unit(s: str) -> str | None`: Normalizes engineering and BOQ units (`cu.m`/`m³` -> `cum`, `sq.m`/`m²` -> `sqm`, `rmt` -> `rm`, `M.T.` -> `mt`, `Nos.` -> `nos`, `L.S.` -> `ls`, etc.).

2. **Ingest Classification (`backend/pipeline/ingest/__init__.py`)**
   - `classify(path: Path) -> DocKind`: Classifies `.dxf`/`.dwg` as `drawing`, inspects `.xlsx`/`.xlsm`/`.csv` sheet names and top rows for `boq`/`schedule`/`other`, and classifies `.pdf` via filename patterns with first-3-page text/vector fallback via PyMuPDF.

3. **Page Rendering (`backend/pipeline/render/__init__.py`)**
   - `render_pages(path: Path, document_id: str, out_dir: Path, dpi: int = 150) -> list[PageInfo]`: Renders PDF pages to `out_dir/{page_no}.png` using PyMuPDF (`pymupdf`) and returns 1-based `PageInfo` dimensions. Supports raster images (`.png`, `.jpg`, `.jpeg`, `.tif`, `.tiff`, `.bmp`); returns `[]` for non-paginated formats (`.xlsx`, `.dxf`, `.dwg`).

4. **Document Extraction (`backend/pipeline/extract/`)**
   - `extract_document(path: Path, document_id: str, kind: DocKind) -> tuple[list[Fact], list[Evidence]]`
   - Deterministic per-document IDs (`EV-<doc_id>-00001`, `FT-<doc_id>-00001`).
   - **Native PDF (`pdf_extract.py`)**: Extracts tables via `pdfplumber` (`find_tables`) with `table_id`, 0-based `row`, normalised `[x0, y0, x1, y1]` top-left `bbox`, and vertically/horizontally merged cell handling (`merged_from_prev_cols`); extracts non-table text lines via PyMuPDF (`get_text("dict", sort=True)`) including cross-line wrap detection for split chainages/design parameters.
   - **Scanned PDF (`pdf_extract.py`)**: Detects pages without a text layer (`< 20` chars) and runs `pytesseract` (if `tesseract` is on `PATH`) or `paddleocr` (if installed) emitting `source="ocr"` with `attrs.confidence`. When neither OCR engine is available, emits `Evidence` with `source="ocr"`, `raw_text="OCR_UNAVAILABLE"`, and `attrs.no_text_layer=True`.
   - **Page failure resilience**: Per-page parse exceptions log a warning and emit an `Evidence` row with `raw_text="PAGE_PARSE_FAILED"` and `attrs={"parse_failed": True, "error": ...}` while continuing subsequent pages.
   - **Schedules, BOQ, DPR, Reference (`tables.py`, `patterns.py`, `xlsx_extract.py`)**:
     - Technical schedule rows emit `structure` (`key` as written, `attrs`: `type`, `span`, `dimensions`, `chainage_m`), `span`, `dimension`, `quantity`, `unit`, and `chainage` Facts.
     - BOQ tables (PDF & XLSX) emit `boq_line` Facts (`item_code`, `description`, `quantity`, `unit`, `rate`, `amount`) and `total` Facts.
     - Reference PDFs read `code` and `edition` from pages 1–2 and emit `clause_ref` Facts for numbered clauses and `Table ...` headings.
     - DPR reports emit `section` Facts for chapter/section headings, `chainage`, `design_param`, and `structure` Facts.
   - **CAD (`cad_extract.py`)**: Extracts `TEXT` and `MTEXT` entities from DXF via `ezdxf` (`source="dxf"`, `bbox=None`, `table_id=layer`, `row=entity_index`), emitting `structure`, `chainage`, `span`, and `dimension` Facts. For DWG, invokes `ODAFileConverter` if on `PATH`, or emits a drawing-level `section` Fact (`key="dwg_conversion_needed"`) with `attrs.conversion_needed=True`.

## Supported Formats

| Format | Extensions | Behavior |
|---|---|---|
| PDF (native) | `.pdf` | `pdfplumber` tables + `pymupdf` text layout & normalised bboxes |
| PDF (scanned) | `.pdf` | `pytesseract` / `paddleocr` if available; `OCR_UNAVAILABLE` Evidence fallback |
| Spreadsheets | `.xlsx`, `.xlsm`, `.csv` | `openpyxl` (with merged-cell expansion) / `csv`; `source="xlsx"`, `bbox=None` |
| CAD (DXF) | `.dxf` | `ezdxf` `TEXT` and `MTEXT` entities; `source="dxf"`, `bbox=None` |
| CAD (DWG) | `.dwg` | `ODAFileConverter` if on `PATH`; otherwise conversion-needed Fact |

## How to Run

From `backend/`:

```powershell
# Run extraction unit & fixture tests
pytest tests/extract -v

# Run CLI summary on a document
python -m pipeline.extract.cli data/sample/<file>
```

## Sample Pack Status & Known Gaps

- **Sample pack (`data/sample/`)**: `data/sample/` is currently empty in this workspace, so extraction could not yet be run against the organisers' sample pack files to report specific failing pages or tables on those files.
- **OCR / DWG runtime tools**: Neither `tesseract` nor `ODAFileConverter` is installed on `PATH` in this environment (and `paddleocr` is not installed). Scanned PDFs therefore exercise the `OCR_UNAVAILABLE` fallback and `.dwg` files emit the conversion-needed Fact; full OCR line extraction was verified via a mocked `_try_ocr_page` unit test.
- **Borderless tables**: `pdfplumber.find_tables()` uses default line-based table detection; borderless whitespace-aligned tables in PDFs fall back to line-level `source="text"` extraction rather than `source="table"`.

## Test Coverage

All 56 tests in `backend/tests/extract/` pass (`pytest tests/extract -v` -> `56 passed in 5.16s`):
- `tests/extract/test_normalize.py`: Chainage variants, Indian numbers/currency/multipliers, and unit normalization.
- `tests/extract/test_ingest_render.py`: Filename & content-based `classify()`, `render_pages()` PNG output and non-PDF handling.
- `tests/extract/test_extract.py`: Determinism, `evidence_ids` referential integrity, DPR chapters/chainages/design params, ReportLab schedule table with vertically merged cells, BOQ PDF & XLSX with totals, IRC reference `clause_ref` & title-page metadata, scanned-page `OCR_UNAVAILABLE` & mocked OCR, DXF `TEXT`/`MTEXT` & DWG conversion-needed fallback, page parse failure warning/Evidence handling, and CLI output verification.
