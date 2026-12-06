# Open Items (`submission/OPEN_ITEMS.md`)

All dependencies outside `DOC` ownership required prior to final submission packaging are tracked here so that [04_technical_documentation.md](04_technical_documentation.md) contains no `TBD` lines.

## Open Cross-Agent Items

| ID | Item | Target File(s) | Blocking Owner(s) | Action Required |
| --- | --- | --- | --- | --- |
| `OPEN-02` | Live evaluation metrics in `eval/report.md` | [eval/report.md](../eval/report.md), [submission/04_technical_documentation.md](04_technical_documentation.md) | `QA` / `EXT` / `CHK` | [eval/report.md](../eval/report.md) currently has `status: skipped_no_sample` (`0` seeded errors, `N/A` recall/precision). Extract `data/sample/NH753B Sagbara Netrang-20261206T055434Z-1-001.zip`, resolve cross-agent gaps in `docs/requests/QA.md`, re-run `bash scripts/smoke.sh`, and copy exact unrounded metrics into Section 4 of `04_technical_documentation.md`. |
| `OPEN-03` | Seeded run PDF and XLSX annexures | [submission/03_sample_outputs/](03_sample_outputs/) | `REP` (`pipeline/report`) + `QA` | Implement `pipeline.report.build_annexure`, run the seeded pack, copy `DPR_review_<id>.pdf` and `DPR_review_<id>.xlsx` into `submission/03_sample_outputs/`, and populate the minimal page-reference table in `index.md`. |
| `OPEN-04` | Pre-recorded 3-minute demo fallback clip | [submission/demo/](demo/) | `REP` + `QA` + `FE` | `scripts/dev.sh` and `frontend/src/App.tsx` are complete; once `pipeline/explain`, `pipeline/report`, and the extracted sample pack run end-to-end, record `submission/demo/demo_fallback.mp4`. |
| `OPEN-06` | Backend dependency manifest (`requirements.txt` / `pyproject.toml`) | `backend/` | `LEAD` / `API` | Add pinned `requirements.txt` or `pyproject.toml` so [README.md](../README.md) setup can reference a single `pip install -r` command. |

## Closed Items

| ID | Item | Resolution |
| --- | --- | --- |
| `OPEN-01` | Official NHAI Hackathon 8.0 problem statement text | **Closed.** Extracted verbatim text from [docs/source/Hackathon Notice.pdf](../docs/source/Hackathon%20Notice.pdf) into [docs/problem.md](../docs/problem.md) (requirements kept word for word). |
| `OPEN-05` | Repository `LICENSE` file & PyMuPDF licence alignment | **Closed.** Documented Option 1 (`GNU AGPL-3.0` while `pymupdf` is linked) and Option 2 (`MIT` conditional on `pymupdf` replacement or commercial Artifex licence) in [04_technical_documentation.md](04_technical_documentation.md#6-licensing-options-and-decision), added GNU AGPL-3.0 [LICENSE](../LICENSE), and aligned [README.md](../README.md). |
