# QA & Eval Status Report (`docs/status/QA.md`)

## What Works
- **Seeded error generator (`eval/seeded/make_seeded.py`):** Copies `data/sample/` to `data/seeded/` (gitignored) and injects 9 labelled edits across XLSX BOQ (`openpyxl` with formula-cache preservation), ReportLab-regenerated v2 PDFs (`pymupdf` geometry + `reportlab` rendering), and DXF drawings (`ezdxf`), writing `eval/seeded/ground_truth.json` (gitignored) validated against `eval/seeded/ground_truth.schema.json`.
  - Covered types (9): `chainage_typo`, `structure_count_mismatch`, `span_mismatch`, `boq_line_arithmetic`, `boq_total_mismatch`, `boq_duplicate_code`, `unit_mismatch`, `superseded_code_citation`, `struct_missing_in_drawing`.
- **Evaluation harness (`eval/run_eval.py`):** Runs the FastAPI `TestClient` pipeline in an isolated temporary `DPR_STORAGE` directory, matches emitted observations 1-to-1 against `ground_truth.json` (exact `rule_id` pass first, then explicitly labelled `(category, severity)` fallback pass), computes overall and per-severity recall, precision, misses, and unmatched false positives for review, and writes `eval/report.md` and `eval/report.json`.
- **E2E smoke test (`backend/tests/e2e/test_smoke.py`):** Uses FastAPI `TestClient` to create a run, upload the seeded pack, poll `/process` to `ready`, list observations, post `accept` and `reject` decisions, verify the audit hash chain via `GET /api/audit` and `POST /api/audit/verify`, and verify PDF and XLSX annexure exports. Skips cleanly with a clear reason when `data/sample/` is absent/empty.
- **Dev & smoke scripts (`scripts/dev.sh`, `scripts/smoke.sh`):**
  - `scripts/dev.sh` launches `uvicorn` on port `8000` (`logs/backend.log`) and Vite on port `5173` (`logs/frontend.log`).
  - `scripts/smoke.sh` runs `backend/tests/e2e/test_smoke.py`, generates the seeded pack when `data/sample/` is populated, runs `eval/run_eval.py`, and prints a one-screen summary.

## How to Run
```bash
# Run QA tooling unit tests + all backend tests
pytest eval/test_eval_tooling.py backend/tests/ -v -rs

# Run end-to-end smoke + evaluation summary (once data/sample/ is populated)
bash scripts/smoke.sh

# Start backend (8000) and frontend (5173) for demo
bash scripts/dev.sh
```

## Observed Numbers
- **Test Suite (`pytest eval/test_eval_tooling.py backend/tests/ -v -rs`):** `96 passed, 1 skipped` (`backend/tests/e2e/test_smoke.py` skipped because `data/sample/` is absent).
- **Frontend Lint (`cd frontend && npm run lint`):** passed (`tsc --noEmit` exit 0); `npm test` exits 1 (`No test files found`).
- **Live Evaluation (`eval/run_eval.py` against workspace `data/sample/`):** `status=skipped_no_sample` (`0/0` because `data/sample/` is empty).
- **Synthetic 9-Error Pipeline Dry Run (temporary fixture in `tempfile`, before `data/sample/` drop):**
  - Run status: `ready` (with warning: `explain stage skipped: pipeline.explain.enrich not implemented yet`)
  - Seeded errors: `9` | Observations emitted: `4`
  - Recall (overall): `0.3333` (`33.3%` — `2` exact `rule_id` matches [`P2-BOQ-LINE-ARITHMETIC`, `P2-BOQ-DUPLICATE-CODE`], `1` fallback `(category, severity)` match)
  - Precision: `0.75` (`75.0%` — `1` unmatched false positive `P1-STRUCT-MISSING-IN-SCHEDULE` on `BC-02`)
  - Misses (`6`): `ERR-002` (`boq_total_mismatch`), `ERR-003` (`unit_mismatch`), `ERR-005` (`chainage_typo`), `ERR-006` (`structure_count_mismatch`), `ERR-007` (`span_mismatch`), `ERR-008` (`superseded_code_citation`)

## Top Three Risks to the Demo
1. **`data/sample/` is still absent and `pipeline.explain` / `pipeline.report` (`REP`) are unimplemented stubs (`NotImplementedError`):**
   - E2E smoke test skips without `data/sample/`, and PDF/XLSX annexure exports return `501 NOT_IMPLEMENTED`, which directly blocks Demo Definition of Done items #2, #7, and #8.
2. **Low end-to-end recall (`33.3%` on synthetic 9-error dry run) due to `EXT` -> `CHK` fact-role & prose-extraction gaps:**
   - `extract_pdf` and `extract_xlsx` do not attach `doc_kind` to `Evidence.attrs`/`Fact.attrs` (nor `total_type="boq"` on BOQ totals), causing `Schedule` and `Reference` PDFs without ruled tables to be misattributed as `"text"` and BOQ totals to be ignored by `check_boq_total`. Additionally, DPR prose extraction does not yet emit narrative `clause_ref`, `span`, structure-count `quantity`, or line-linked `structure_id` on `chainage` facts. See `docs/requests/QA.md` items #2–#3.
3. **Missing `unit_mismatch` rule and multi-sheet BOQ subtotal mismatch (`CHK`):**
   - No rule in `backend/pipeline/rules/definitions/` checks incompatible units (`ERR-003`), and `check_boq_total` filters by `boq_section` rather than `table_id`, which risks false-positive total mismatches on multi-sheet BOQ workbooks. See `docs/requests/QA.md` item #4.
