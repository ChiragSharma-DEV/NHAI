# Agent Status Report: REP (`pipeline.explain`, `pipeline.report`)

## What Works
- **Annexure Report Exporter (`backend/pipeline/report/__init__.py`)**:
  - `build_annexure(run, observations, coverage, evidence_by_id, fmt) -> bytes` supports `"pdf"` and `"xlsx"` (raises `ValueError` for unsupported formats), wired directly to `GET /api/runs/{run_id}/export?format=pdf|xlsx`.
  - **PDF (`backend/pipeline/report/pdf_builder.py`, ReportLab)**:
    - **Cover & Executive Summary**: Run metadata (`id`, `name`, `status`, `document_count`, `coverage_percent`, timestamps), severity counts table (`Critical`, `Major`, `Minor`, `Advisory`, `Total`), officer decision status breakdown, pipeline warnings, and AI decision-support notice.
    - **Verification Coverage Certificate**: Coverage & AI disclaimers (`AI_DISCLAIMER` and `COVERAGE_DISCLAIMER` in `backend/pipeline/report/common.py`), overall checked/unchecked/percent metrics, per-document coverage breakdown table, and unchecked units table with `unchecked_reason`.
    - **Observations by Severity**: Grouped in deterministic order (`critical`, `major`, `minor`, `advisory`), displaying expected vs. found values, context, officer decision status, evidence references (evidence ID, document ID, page, source, table/row, sanitized snippet), and clause references showing `"clause to be verified"` whenever `verified=False`. Empty runs and zero-count severity buckets render explicit non-empty placeholder text so no section or page is blank.
    - Sanitizes `₹` to `Rs. ` for Helvetica compatibility and XML-escapes dynamic text before ReportLab `Paragraph` construction.
  - **XLSX (`backend/pipeline/report/xlsx_builder.py`, OpenPyXL)**:
    - Generates four styled worksheets in exact order: `Summary`, `Observations`, `Coverage`, `Evidence`.
    - `Summary` includes AI disclaimer, run metadata, severity counts, and status counts.
    - `Observations` orders observations by severity, includes `Clause Refs`, explicit `Clause Verification` (`"clause to be verified"` when empty or `verified=False`), `Evidence IDs`, `Context`, and `Decision`.
    - `Coverage` includes `COVERAGE_DISCLAIMER`, overall metrics, per-document table, and unchecked units table.
    - `Evidence` lists every `Evidence` record with document/page/source/table/row/bbox, raw text, linked observation IDs, and attrs.
    - Stores strings with `data_type = "s"` (preventing formula evaluation on leading `=`) and strips illegal XML control characters; empty runs populate explicit placeholder rows so no sheet is empty.
- **Explanation Enricher (`backend/pipeline/explain/__init__.py`, `backend/pipeline/explain/templater.py`)**:
  - `enrich(obs, facts_by_id, evidence_by_id) -> Observation` performs deterministic, idempotent template enrichment by default, sets `ai_generated=True`, preserves `severity`, `expected`, and `found` untouched, adds grounded page citations (`p. <page>`) and `"clause to be verified"` notes for unverified clauses, and enforces a numeric/ID grounding guard so no number is changed or invented.
  - Optional local Ollama mode activates only when `OLLAMA_MODEL` is set (connecting to `OLLAMA_URL`, default `http://localhost:11434`), verifies that the generated text introduces no ungrounded numbers/IDs and drops no numbers from `obs.summary`, and falls back cleanly to template mode when unreachable or ungrounded.
- **Tests (`backend/tests/report/`)**:
  - `backend/tests/report/test_report.py`: Re-opens generated PDF (`pypdf.PdfReader`) and XLSX (`openpyxl.load_workbook`), verifies cover severity counts, coverage certificate + disclaimer, observations by severity, evidence & clause refs (`"clause to be verified"`), special character safety, empty-run non-empty sections, and invalid format error.
  - `backend/tests/report/test_explain.py`: Verifies sparse template enrichment, `"clause to be verified"` handling, idempotency, zero number changes/additions across all 13 observations of `tests.checks.fixtures.build_seeded_fixture`, and Ollama hallucination rejection / offline fallback.
  - `backend/tests/report/test_export_api.py`: End-to-end FastAPI `TestClient` tests verifying `GET /api/runs/{id}/export?format=pdf` and `?format=xlsx` return `200` with valid headers and re-openable PDF/XLSX files for a processed run, plus `404` / `422` error handling.

## Owned Output Paths
- `backend/pipeline/explain/__init__.py`
- `backend/pipeline/explain/templater.py`
- `backend/pipeline/report/__init__.py`
- `backend/pipeline/report/common.py`
- `backend/pipeline/report/pdf_builder.py`
- `backend/pipeline/report/xlsx_builder.py`
- `backend/tests/report/__init__.py`
- `backend/tests/report/test_explain.py`
- `backend/tests/report/test_report.py`
- `backend/tests/report/test_export_api.py`
- `docs/requests/REP.md`
- `docs/status/REP.md`

## Exact Verification Commands & Observed Results
Executed from `e:\HACKATHON\NHAI\backend`:

1. REP module & API export test suite:
   ```powershell
   python -m pytest tests/report -v
   ```
   Result: `9 passed in 6.22s`

2. Backend module suites (`tests/api`, `tests/checks`, `tests/extract`, `tests/report`):
   ```powershell
   python -m pytest tests/api tests/checks tests/extract tests/report -q
   ```
   Result: `109 passed in 15.01s`

3. Linter on REP owned paths:
   ```powershell
   uvx ruff check pipeline/explain pipeline/report tests/report
   ```
   Result: `All checks passed!`

4. Full `backend/tests/` run (including E2E smoke test):
   ```powershell
   python -m pytest tests/ -q -rs
   ```
   Result: `1 failed, 109 passed in 43.22s` — the sole failure is `tests/e2e/test_smoke.py::test_e2e_seeded_pack_workflow` at document upload because `data/sample/` currently holds an unextracted archive (`NH753B Sagbara Netrang-20261206T055434Z-1-001.zip`), which `POST /api/runs/{run_id}/documents` rejects with `400 VALIDATION: Unsupported file extension '.zip'`.

## Known Gaps
- `tests/e2e/test_smoke.py` requires `data/sample/` to contain unpacked document files (`.pdf`, `.xlsx`, `.dxf`, etc.) rather than a `.zip` archive; tracked in `docs/requests/REP.md`.
- `submission/03_sample_outputs/` PDF/XLSX exports (requested in `docs/requests/DOC.md`) are pending `data/sample/` unpacking and a completed seeded E2E run.
