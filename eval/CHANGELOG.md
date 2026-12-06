# Evaluation Changelog (`eval/CHANGELOG.md`)

Log any change to `eval/seeded/ground_truth.json` or seeded edit definitions made after viewing evaluation results, with the exact reason.

| Date | Change | Reason |
|---|---|---|
| 2026-12-06 | Initial seeded generator (`eval/seeded/make_seeded.py`), schema (`eval/seeded/ground_truth.schema.json`), and harness (`eval/run_eval.py`) created. | Baseline before `data/sample/` was available. |
| 2026-12-06 | Updated `make_seeded.py` pre-eval to unpack nested `.zip` archives, skip >200 MB / unsupported files, avoid `:.6g` scientific notation in XLSX cell parsing, detect `Unit.` (trailing dot) and `Total Rs.` rows, and match NH-753B span/count/TCS patterns. | Needed to apply all 9 seeded error types to the real `NH753B Sagbara Netrang` pack prior to running `eval/run_eval.py`. `eval/seeded/ground_truth.json` was **not** modified after viewing `eval/run_eval.py` results. |
| 2026-12-06 | Pinned `make_seeded.py` edit eligibility cap at `200 MB` (independent of `API` `MAX_UPLOAD_BYTES = 500 MB`) and fixed `partition_unlabelled_drawing_observations` to use `any(...)`. | Prevents `make_seeded.py` from modifying the 2 unlabelled drawing PDFs (`NH 753B - Plan & Profile.pdf`, `Netrang Road Furniture Drawing.pdf`) when `MAX_UPLOAD_BYTES` is 500 MB, keeping all 9 seeded errors on the 10 seeded files (`ERR-009` on `NH 753B TCS -02-09-2026.pdf`). |
