# Open Items (`submission/OPEN_ITEMS.md`)

All open dependencies outside `DOC` ownership required prior to final submission packaging are tracked here so that [04_technical_documentation.md](04_technical_documentation.md) contains no `TBD` lines.

| ID | Item | Target File(s) | Blocking Owner(s) | Action Required |
| --- | --- | --- | --- | --- |
| `OPEN-01` | Verbatim official NHAI Hackathon 8.0 problem statement text | [docs/problem.md](../docs/problem.md) | `LEAD` / Organisers | Supply the verbatim official problem statement text so `docs/problem.md` replaces the `CONTRACT.md` Scope Lock fallback notice. |
| `OPEN-02` | Seeded evaluation metrics (`eval/report.md`) | [eval/report.md](../eval/report.md), [submission/04_technical_documentation.md](04_technical_documentation.md) | `QA` / `LEAD` | Generate `eval/report.md` (recall, precision, misses, latency) and copy exact unrounded values into Section 4 of technical documentation. |
| `OPEN-03` | Seeded run PDF and XLSX annexures | [submission/03_sample_outputs/](03_sample_outputs/) | `REP` (`pipeline/report`) + `QA` | Implement `pipeline.report.build_annexure`, run the seeded pack, copy `DPR_review_<id>.pdf` and `DPR_review_<id>.xlsx` into `submission/03_sample_outputs/`, and populate the page-reference table in `index.md`. |
| `OPEN-04` | Pre-recorded 3-minute demo fallback clip | [submission/demo/](demo/) | `FE` + `API` + `QA` | Wire `frontend/src/App.tsx` routes, finish `pipeline/explain` and `pipeline/report`, add `scripts/dev.sh`, and record `submission/demo/demo_fallback.mp4`. |
| `OPEN-05` | Repository `LICENSE` file & PyMuPDF procurement sign-off | Root `LICENSE`, [README.md](../README.md) | `LEAD` | Confirm MIT (or chosen OSI licence) for original code, add root `LICENSE`, and note PyMuPDF AGPL-3.0 procurement/replacement plan. |
| `OPEN-06` | Backend dependency manifest (`requirements.txt` / `pyproject.toml`) | `backend/` | `LEAD` / `API` | Add pinned `requirements.txt` or `pyproject.toml` so `README.md` setup can reference a single `pip install -r` command. |
