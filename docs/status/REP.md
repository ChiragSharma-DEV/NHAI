# Agent Status Report: REP (`pipeline.explain`, `pipeline.report`)

Branch: `agent/rep`

## What Changed
- **Annexure Report Exporter (`backend/pipeline/report/`)**:
  - `backend/pipeline/report/__init__.py`: `build_annexure(run, observations, coverage, evidence_by_id, fmt) -> bytes` dispatches `"pdf"` and `"xlsx"` and raises `ValueError` for unsupported formats.
  - `backend/pipeline/report/common.py`: `AI_DISCLAIMER`, `COVERAGE_DISCLAIMER`, deterministic severity sorting (`critical`, `major`, `minor`, `advisory`), `ClauseRef` formatting (`"clause to be verified"` when `verified=False`), evidence citation formatting, and PDF/XLSX text sanitization.
  - `backend/pipeline/report/pdf_builder.py`: ReportLab PDF annexure with cover & severity counts, Verification Coverage Certificate with disclaimers, per-document breakdown and unchecked units, and observations grouped by severity with evidence references and clause verification tags (explicit placeholder text on empty runs/buckets so no section or page is empty).
  - `backend/pipeline/report/xlsx_builder.py`: OpenPyXL workbook with four sheets (`Summary`, `Observations`, `Coverage`, `Evidence`), safe string cell typing (`data_type = "s"`), control-char stripping, and explicit placeholder rows on empty runs.
- **Explanation Enricher (`backend/pipeline/explain/`)**:
  - `backend/pipeline/explain/__init__.py` and `backend/pipeline/explain/templater.py`: `enrich(obs, facts_by_id, evidence_by_id) -> Observation` performs deterministic, idempotent template enrichment with `ai_generated=True`, preserves `severity`, `expected`, `found`, and all existing numbers, cites grounded page references and `"clause to be verified"` when `verified=False`, and avoids scanning `facts_by_id` in template mode so `enrich()` scales as `O(len(obs.evidence_ids))` when `OLLAMA_MODEL` is unset. Optional local Ollama mode runs only when `OLLAMA_MODEL` is configured and falls back to template mode if unreachable or if any numeric/ID grounding check fails.
- **Tests (`backend/tests/report/`)**:
  - `backend/tests/report/__init__.py`
  - `backend/tests/report/test_report.py`
  - `backend/tests/report/test_explain.py`
  - `backend/tests/report/test_export_api.py`
- **Cross-agent docs**:
  - `docs/requests/REP.md`
  - `docs/status/REP.md`

## Exact Commands Run & Exit Codes
All commands executed from `e:\HACKATHON\NHAI\backend` on branch `agent/rep`:

1. `python -m pytest tests/report -v`
   - Exit code: `0`
   - Result: `9 passed in 7.55s`
2. `uvx ruff check pipeline/explain pipeline/report tests/report`
   - Exit code: `0`
   - Result: `All checks passed!`
3. `python -m pytest tests/api tests/checks tests/extract tests/report -q`
   - Exit code: `0`
   - Result: `110 passed in 13.25s`

## What Could Not Be Verified
- **Full E2E smoke & eval against live sample pack (`tests/e2e/test_smoke.py`, `eval/run_eval.py`)**: Not executed in this session (per `docs/status/INTEGRATION.md`, `tests/e2e/test_smoke.py` currently times out upstream in `status='processing'` at the 300s/900s polling loop before reaching `/export`).
- **Live Ollama server inference**: Only mocked Ollama responses (grounded vs. hallucinated numbers) and `URLError` offline fallback were tested; no live local Ollama daemon was queried.
- **Frontend download UI**: Not exercised from browser; backend `GET /api/runs/{run_id}/export?format=pdf|xlsx` headers and payloads were verified via FastAPI `TestClient`.

## Known Gaps
- `submission/03_sample_outputs/` sample PDF/XLSX files (requested in `docs/requests/DOC.md`) remain pending completion of the upstream E2E run on `data/sample/` (tracked in `docs/requests/REP.md`).
