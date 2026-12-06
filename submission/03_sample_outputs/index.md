# Sample Outputs Index (`submission/03_sample_outputs/`)

This directory holds the exported **PDF** and **XLSX** appraisal annexures generated from the seeded evaluation run, along with this page-reference index.

## Expected Files

Per `backend/app/api/runs.py` (`GET /api/runs/{run_id}/export?format=pdf|xlsx`):

- `DPR_review_<run_short_id>.pdf` — Official PDF appraisal annexure (observations, evidence citations, decisions, coverage certificate).
- `DPR_review_<run_short_id>.xlsx` — Structured Excel workbook with observation rows, evidence references, reconciliation summary, and coverage breakdown.

**Current status**: Pending completion of `pipeline/report/build_annexure` (`REP`) and the seeded sample run (`QA` / `data/sample/`). Tracked in [docs/requests/DOC.md](../../docs/requests/DOC.md) and [submission/OPEN_ITEMS.md](../OPEN_ITEMS.md).

---

## How Evidence Page References Map to Observations

Every `Observation` returned by `GET /api/runs/{run_id}/observations` and exported in the annexures links to `Evidence` records via `evidence_ids`, `expected.evidence_ids`, and `found.evidence_ids`. Each `Evidence` record (`GET /api/evidence/{evidence_id}`) provides:

| Field | Meaning |
| --- | --- |
| `document_id` | Source document ID (`DOC-<8 hex>`) resolving to filename and `DocKind` |
| `page` | 1-based page number in the rendered document PNG (`/api/documents/{doc_id}/pages/{page}.png`) |
| `bbox` | Normalized `[x0, y0, x1, y1]` in `0..1` (top-left origin), or `null` for non-paginated `.xlsx`/`.dxf` sources |
| `table_id`, `row` | Table/sheet/CAD layer identifier and 0-based row index |
| `source` | Extraction channel (`text`, `table`, `ocr`, `dxf`, or `xlsx`) |

---

## Seeded Run Findings & Page Reference Table

To be populated directly from the seeded run export once `DPR_review_<run_short_id>.pdf` and `DPR_review_<run_short_id>.xlsx` are generated (zero synthetic or mock findings are substituted here). Per `docs/source/Hackathon Notice.pdf`: *"The sample DPR material is provided solely for the purpose of this Hackathon. It shall not be shared, published or used for any other purpose."* Only minimal evidence snippets needed to explain each finding's page reference may appear here.

| Observation ID | Rule ID | Severity | Source Document(s) | Page / Sheet / Row Reference | Evidence ID(s) |
| --- | --- | --- | --- | --- | --- |
| *Pending seeded run* | — | — | — | — | — |
