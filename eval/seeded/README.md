# Seeded Error Set (`eval/seeded/`)

`make_seeded.py` builds a controlled, labelled evaluation pack from `data/sample/` without altering `data/sample/` or committing any sample-derived content.

## Outputs (Gitignored)
- Seeded documents: `data/seeded/` (gitignored under `data/`)
- Ground truth labels: `eval/seeded/ground_truth.json` (gitignored explicitly in `.gitignore`)
- Committed schema: `eval/seeded/ground_truth.schema.json`

## Seeded Error Types and Edit Choices

| # | Error Type | Target Medium | Edit Strategy | Expected Rule ID | Expected Severity |
|---|------------|---------------|---------------|------------------|-------------------|
| 1 | `chainage_typo` | DPR / Schedule PDF (`reportlab` v2) | Shifts an existing chainage by `+45 m` (exceeding the 10 m tolerance). | `P1-CHAINAGE-MISMATCH` | `minor` |
| 2 | `structure_count_mismatch` | DPR Report PDF (`reportlab` v2) | Alters a stated structure count (e.g., `N` culverts/bridges -> `N +/- 2`) while keeping the schedule unchanged. | `P1-COUNT-MISMATCH` | `major` |
| 3 | `span_mismatch` | DPR / Schedule PDF (`reportlab` v2) | Alters one span length in an `N x L m` arrangement (e.g., `+5 m`). | `P1-SPAN-DIM-MISMATCH` | `major` |
| 4 | `boq_line_arithmetic` | BOQ XLSX (`openpyxl`) | Scales one BOQ line's `Amount` by `1.15x` while leaving `Quantity` and `Rate` unchanged. | `P2-BOQ-LINE-ARITHMETIC` | `major` |
| 5 | `boq_total_mismatch` | BOQ XLSX (`openpyxl`) | Modifies a stated `Total`/`Grand Total` cell (e.g., `0.91x`) without altering line amounts. | `P2-BOQ-TOTAL-MISMATCH` | `major` |
| 6 | `boq_duplicate_code` | BOQ XLSX (`openpyxl`) | Inserts a duplicate row with an existing BOQ item code and a `1.4x` different quantity (keeping `amount = qty * rate` so line-arithmetic does not false-trigger). | `P2-BOQ-DUPLICATE-CODE` | `major` |
| 7 | `unit_mismatch` | BOQ XLSX (`openpyxl`) | Replaces a BOQ row's unit with an incompatible unit (e.g., `cum` -> `sqm`, `MT` -> `nos`). | `P1-UNIT-MISMATCH` | `minor` |
| 8 | `superseded_code_citation` | DPR Report PDF (`reportlab` v2) | Downgrades a current IRC/MoRTH standard edition to an older edition (e.g., `IRC:SP:84-2019` -> `IRC:SP:84-2014`). | `P5-CODE-EDITION-DRIFT` | `advisory` |
| 9 | `struct_missing_in_drawing` | Drawing DXF (`ezdxf`) or PDF (`reportlab` v2) | Removes all label entities/text for one scheduled structure ID from the drawing. | `P1-STRUCT-MISSING-IN-DRAWING` | `critical` |

## Technical Notes
- **XLSX formula preservation:** `make_seeded.py` snapshots evaluated formula values with `openpyxl(..., data_only=True)` before editing and materializes untouched formula cells to their cached numeric values, preventing `openpyxl` saves from wiping cached values that `pipeline.extract.xlsx_extract` reads via `data_only=True`.
- **Isolated BOQ total vs. line arithmetic:** When the BOQ has at least two total/subtotal rows, the sheet carrying the `boq_line_arithmetic` edit has its local subtotal adjusted by the same delta so `boq_total_mismatch` is tested cleanly on a separate total row. On single-total BOQs, both edits coexist and are documented in `ground_truth.json`.
- **ReportLab PDF v2 regeneration:** `_extract_pdf_page_models` captures page dimensions, vector lines/rectangles (table borders), and merged line spans with coordinates via PyMuPDF, then `_render_pdf_v2_reportlab` re-draws all pages at matching coordinates so downstream `pdfplumber` / `pymupdf` extractors see consistent geometry.
- **Reference documents:** Files classified as `reference` are copied verbatim and never modified.

## Usage
```bash
python eval/seeded/make_seeded.py
```
