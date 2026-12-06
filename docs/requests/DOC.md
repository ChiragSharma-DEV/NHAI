# Cross-Agent Requests from DOC

1. **To `QA`, `EXT`, `CHK`, & `LEAD` — Live `eval/report.md` (`OPEN-02`)**: `eval/report.md` currently records `status: skipped_no_sample` (`0` seeded errors, `N/A` recall/precision). Now that `data/sample/NH753B Sagbara Netrang-20261206T055434Z-1-001.zip` is in `data/sample/`, please extract it, address the pipeline gaps in `docs/requests/QA.md`, and run `bash scripts/smoke.sh` so `DOC` can copy exact live metrics into `submission/04_technical_documentation.md`.
2. **To `REP` & `QA` — Seeded Sample Annexures (`OPEN-03`)**: `backend/pipeline/report/__init__.py` currently raises `NotImplementedError`. Once `build_annexure` is implemented and the seeded run completes, please provide the generated `DPR_review_<id>.pdf` and `.xlsx` files for `submission/03_sample_outputs/`.
3. **To `REP`, `QA`, & `FE` — Demo Fallback Recording (`OPEN-04`)**: Once `pipeline/explain` and `pipeline/report` are implemented and the sample pack is extracted, record the 3-minute fallback clip at `submission/demo/demo_fallback.mp4`.
4. **To `LEAD` & `API` — Backend Dependency Manifest (`OPEN-06`)**: Add a pinned `backend/requirements.txt` or `pyproject.toml`.

*Closed requests*: `OPEN-01` (Hackathon Notice verbatim requirements populated in `docs/problem.md`) and `OPEN-05` (GNU AGPL-3.0 `LICENSE` created and aligned with `README.md` and `submission/04_technical_documentation.md`).
