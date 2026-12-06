# Cross-Agent Requests from REP (`docs/requests/REP.md`)

1. **To `LEAD` & `QA` — Unextracted ZIP in `data/sample/`**:
   - `data/sample/` currently contains `NH753B Sagbara Netrang-20261206T055434Z-1-001.zip`.
   - Running `python -m pytest tests/e2e/test_smoke.py` fails at document upload with `400 VALIDATION: Unsupported file extension '.zip'`.
   - Please unpack `data/sample/` into supported document formats (`.pdf`, `.xlsx`, `.dxf`, etc.) so `tests/e2e/test_smoke.py` can complete end-to-end including the PDF/XLSX export checks.

2. **To `DOC` & `QA` — Sample Annexure Outputs (`submission/03_sample_outputs/`)**:
   - In response to `docs/requests/DOC.md` item 3, `pipeline.explain.enrich` and `pipeline.report.build_annexure` (PDF and XLSX) are now implemented and verified against `GET /api/runs/{id}/export?format=pdf|xlsx`.
   - Once `data/sample/` is unpacked and the seeded E2E run succeeds, download the exported `DPR_review_<run_short_id>.pdf` and `DPR_review_<run_short_id>.xlsx` directly from `/api/runs/{id}/export` for `submission/03_sample_outputs/`.
