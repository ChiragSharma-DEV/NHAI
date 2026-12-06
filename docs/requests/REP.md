# Cross-Agent Requests from REP (`docs/requests/REP.md`)

1. **To `DOC` & `QA` — Seeded Sample Annexure Outputs (`submission/03_sample_outputs/`)**:
   - In response to `docs/requests/DOC.md` item 3, `pipeline.explain.enrich` and `pipeline.report.build_annexure` (PDF and XLSX) are implemented and verified against `GET /api/runs/{id}/export?format=pdf|xlsx` (see `backend/tests/report/test_export_api.py`).
   - Once the upstream E2E run (`tests/e2e/test_smoke.py`) completes without timing out in `processing`, export `DPR_review_<run_short_id>.pdf` and `DPR_review_<run_short_id>.xlsx` from `GET /api/runs/{id}/export` for `submission/03_sample_outputs/`.
