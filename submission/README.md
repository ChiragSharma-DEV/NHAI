# Submission Package Index (`submission/`)

All five deliverables for Presentation and Documentation (20 of 100 marks) are indexed below with their purpose and current status. Per `docs/source/Hackathon Notice.pdf`, sample DPR material is used solely for this Hackathon and is not shared, published, or reproduced beyond minimal evidence references.

| # | Deliverable | Path | Purpose | Status |
| --- | --- | --- | --- | --- |
| 1 | Concept Note (2 pages) | [01_concept_note.pdf](01_concept_note.pdf) | Problem framing (sign-off risk), solution, methodology (19 YAML rules), tech stack, NHAI appraisal application, and human-in-the-loop governance (`PDF` via `reportlab`; `python-docx` / `docx` skill unavailable) | Complete |
| 2 | Demo Script & Fallback | [02_demo_script.md](02_demo_script.md), [demo/README.md](demo/README.md) | 3-minute click path opening on a cross-document finding (schedule vs drawing/BOQ) with page highlight, followed by decision gate, audit verify, coverage, and export, plus CLI/mock fallback | Script complete; pre-recorded clip `demo/demo_fallback.mp4` open in [OPEN_ITEMS.md](OPEN_ITEMS.md) |
| 3 | Sample Outputs | [03_sample_outputs/index.md](03_sample_outputs/index.md) | Seeded-run PDF & XLSX annexures and observation-to-page reference index | Index complete; PDF/XLSX annexures pending `REP` + `QA` seeded run in [OPEN_ITEMS.md](OPEN_ITEMS.md) |
| 4 | Technical Documentation | [04_technical_documentation.md](04_technical_documentation.md) | Mermaid architecture diagram, data flow, command-generated rule count (19 rules across 5 files) with clause verification, verbatim `eval/report.md` accuracy section (`skipped_no_sample`), limitations, licensing options & AGPL-3.0 decision, and roadmap (zero `TBD` lines) | Complete (`eval/report.md` currently `skipped_no_sample`) |
| 5 | Source Package README | [../README.md](../README.md) | <10-command setup (`scripts/dev.sh` or manual), owned module table, `data/` restriction notice, and GNU AGPL-3.0 licence aligned with [../LICENSE](../LICENSE) | Complete |

Supporting submission tracking:
- [OPEN_ITEMS.md](OPEN_ITEMS.md) — Open cross-agent items and closed resolutions.
- [../docs/problem.md](../docs/problem.md) — Verbatim requirements from `docs/source/Hackathon Notice.pdf` and `CONTRACT.md` scope lock.
- [../docs/methodology.md](../docs/methodology.md) — Detailed engineering methodology.
