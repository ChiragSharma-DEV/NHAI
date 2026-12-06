# Technical Documentation — DPR Review Assistant (NHAI Hackathon 8.0)

This document describes the implemented architecture, data flow, validation rule families, evaluation status, limitations, licensing decision, and planned extensions for the DPR Review Assistant. All module paths, function names, schemas, and rules trace directly to the repository codebase. Per the Hackathon Notice terms, no bulk sample DPR material is included here.

---

## 1. Architecture Diagram

```mermaid
flowchart TD
    UI["React Workbench (frontend/)"] -->|"HTTP JSON /api/*"| API["FastAPI Service (backend/app/main.py)"]
    API -->|"create / upload / query"| DB["SQLite (storage/app.db)"]
    API -->|"POST /runs/{id}/process"| ORCH["Run Orchestrator (pipeline/run.py)"]

    subgraph PIPELINE["Local Processing Pipeline"]
        direction TB
        ING["1. Ingest (pipeline/ingest)"] --> REN["2. Render 150 DPI PNG (pipeline/render)"]
        REN --> EXT["3. Extract & Normalize (pipeline/extract, normalize)"]
        EXT --> GRAPH["4. Reconciliation Graph (pipeline/graph)"]
        GRAPH --> CHK["5. Rule Engine & Coverage (pipeline/checks, coverage)"]
        CHK --> EXP["6. Explain (pipeline/explain)"]
    end

    ORCH --> ING
    EXP -->|"persist Evidence, Fact, Observation, CoverageUnit"| DB
    EXP -.->|"optional local LLM"| OLLAMA["Local Ollama (OLLAMA_URL)"]

    API -->|"POST /observations/{id}/decision"| PREC["Precedent Matcher (pipeline/precedent)"]
    API -->|"append SHA-256 chain"| AUD["Audit Ledger (app/core/audit.py)"]
    API -->|"GET /runs/{id}/export"| REP["Annexure Exporter (pipeline/report)"]
    PREC --> DB
    AUD --> DB
```

---

## 2. Data Flow

1. **Run Creation and Upload (`app/api/runs.py`)**:
   - `POST /api/runs` creates a `RunRow` (`RUN-<8 hex>`, status `created`).
   - `POST /api/runs/{run_id}/documents` streams uploaded files in 1 MB chunks to `storage/uploads/<run_id>/`, enforces a 200 MB file cap (`413 PAYLOAD_TOO_LARGE`) and allowed extensions (`.pdf`, `.xlsx`, `.xls`, `.csv`, `.dxf`, `.dwg`, `.png`, `.jpg`, `.txt`), computes SHA-256, and assigns `DocKind` via `pipeline.ingest.classify` if `kind` is not provided.
2. **Stage 1 — Ingest (`pipeline/ingest/__init__.py`)**:
   - `classify(path)` maps `.dxf`/`.dwg` to `drawing`, spreadsheets to `boq`/`schedule` via filename and sheet header inspection, and PDFs via filename regex plus keyword scoring across the first three pages (`reference`, `boq`, `schedule`, `drawing`, `dpr_report`, `other`).
3. **Stage 2 — Render (`pipeline/render/__init__.py`)**:
   - `render_pages(path, document_id, out_dir, dpi=150)` renders PDF pages to `storage/pages/<doc_id>/<page_no>.png` using PyMuPDF and converts raster images to PNG. Non-paginated formats (`.xlsx`, `.dxf`, `.dwg`) return an empty `PageInfo` list.
4. **Stage 3 — Extract and Normalize (`pipeline/extract/`, `pipeline/normalize/`)**:
   - `extract_document(path, document_id, kind)` dispatches by extension:
     - **PDF (`pdf_extract.py`)**: Extracts structured tables via `pdfplumber`, text spans with normalized `[x0, y0, x1, y1]` bounding boxes via PyMuPDF, and falls back to `_try_ocr_page` (`pytesseract` on `PATH` or `PaddleOCR` if installed) for scanned pages.
     - **Spreadsheets (`xlsx_extract.py`)**: Reads `.xlsx`/`.xlsm` via `openpyxl` (propagating merged cells) and `.csv` rows into `TableRowRecord`s (`source="xlsx"`).
     - **CAD (`cad_extract.py`)**: Reads `TEXT` and `MTEXT` entities from `.dxf` via `ezdxf` (`source="dxf"`). For `.dwg`, invokes `ODAFileConverter` if on `PATH`; otherwise emits a `dwg_conversion_needed` fact and evidence record.
   - `normalize/__init__.py` standardizes highway chainages (`parse_chainage`: `"KM 12+450"` -> `12450`), Indian numbers (`parse_indian_number`: `"2,00,000"` -> `200000.0`, `"1.5 Cr"` -> `15000000.0`), and engineering units (`normalize_unit`: `"cu.m"` -> `"cum"`, `"sq.m"` -> `"sqm"`).
   - Every extracted `Fact` (`FT-<doc_id>-<5 digits>`) references deterministic `Evidence` IDs (`EV-<doc_id>-<5 digits>`).
5. **Stage 4 — Graph, Rule Evaluation, and Coverage (`pipeline/graph/`, `pipeline/rules/`, `pipeline/checks/`, `pipeline/coverage/`)**:
   - `build_reconciliation_graph` constructs a NetworkX `MultiDiGraph` with `struct:<ID>`, `boq:<CODE>`, and `doc:<document_id>` nodes linked by `in_schedule`, `in_text`, `in_drawing`, and `in_boq` edges.
   - `load_rules` validates YAML rules under `backend/pipeline/rules/definitions/`.
   - `run_all` evaluates rules in deterministic category and ID order, recording checked facts and unchecked reasons in `CoverageTracker`, and emits `ChecksResult(observations, coverage_units)`.
6. **Stage 5 — Explain (`pipeline/explain/__init__.py`)**:
   - `enrich(obs, facts_by_id, evidence_by_id)` is designed to generate officer-facing explanations locally (via `OLLAMA_URL` or deterministic templates) without introducing new numbers, chainages, or IDs. *Current workspace status*: stubbed (`NotImplementedError`); `process_run` logs a warning and preserves structured rule summaries.
7. **Stage 6 — Persist and Serve (`pipeline/run.py`, `app/api/`)**:
   - Persists `EvidenceRow`, `FactRow`, `ObservationRow` (`ai_generated = true`), and `CoverageUnitRow` to SQLite (`app.db`), computes `SeverityCounts` and `coverage_percent`, and sets run status to `ready` (or `failed` if zero output was produced).
8. **Human Review, Audit, and Export (`app/api/observations.py`, `app/core/audit.py`, `app/api/runs.py`)**:
   - Decisions (`accept`, `reject`, `override`) enforce role checks (`critical` requires `actor_role == "approver"`, else `403 FORBIDDEN`), reason length (`>= 10` chars for `reject`/`override`), single-decision immutability (`409 CONFLICT`), precedent recording (`pipeline/precedent/matcher.py`), and atomic append to the SHA-256 hash chain (`AUD-<seq>`).
   - `GET /api/runs/{run_id}/export?format=pdf|xlsx` delegates to `pipeline.report.build_annexure` (*current workspace status*: stubbed returning `501 NOT_IMPLEMENTED` until `REP` implements the exporter).

---

## 3. Validation Check Families

Rule counts below are generated directly from `backend/pipeline/rules/definitions/*.yaml` via `pipeline.rules.load_rules`:

```powershell
cd backend
python -c "from pathlib import Path; from collections import Counter; from pipeline.rules import load_rules; rules = load_rules(Path('pipeline/rules/definitions')); print('total_rules:', len(rules)); print('by_category:', dict(Counter(r.category.value for r in rules)))"
```

Generated output:
- `total_rules: 19`
- `by_category: {'cross_document': 6, 'arithmetic': 4, 'technical': 6, 'completeness': 2, 'code_reference': 1}`

All **19** rules execute via `EVALUATOR_REGISTRY` in `backend/pipeline/checks/engine.py`. Rule severity is fixed in YAML and never modified at runtime.

### 3.1 Family P1: Cross-Document Reconciliation (`p1_cross_document.yaml`, `evaluators_p1.py`, 6 rules)

Reconciles structure presence, counts, spans/dimensions, and chainages across `schedule`, `drawing`, and `text` document roles using the NetworkX reconciliation graph.

| Rule ID | Severity | Evaluator | Clause Reference (`code` / `clause` / `edition`) | `verified` |
| --- | --- | --- | --- | --- |
| `P1-STRUCT-MISSING-IN-DRAWING` | `critical` | `check_structure_missing_in_drawing` | `DPR-RECON` / Schedule vs Drawing Reconciliation / `Project` | `true` |
| `P1-STRUCT-MISSING-IN-TEXT` | `critical` | `check_structure_missing_in_text` | `DPR-RECON` / Schedule vs Text Reconciliation / `Project` | `true` |
| `P1-STRUCT-MISSING-IN-SCHEDULE` | `critical` | `check_structure_missing_in_schedule` | `DPR-RECON` / Drawing/Text vs Schedule Reconciliation / `Project` | `true` |
| `P1-COUNT-MISMATCH` | `major` | `check_count_mismatch` | `DPR-RECON` / Structure Count Reconciliation / `Project` | `true` |
| `P1-SPAN-DIM-MISMATCH` | `major` | `check_span_dimension_mismatch` | `DPR-RECON` / Span and Dimension Reconciliation / `Project` | `true` |
| `P1-CHAINAGE-MISMATCH` | `minor` | `check_chainage_mismatch` (`tolerance_m: 10`) | `DPR-RECON` / Project Parameter - Chainage Tolerance / `Project` | `true` |

*Notes*: Absence checks cite the schedule or text/drawing evidence where the structure was found or expected. Chainage comparisons convert values to integer metres and flag differences exceeding the 10 m project parameter.

### 3.2 Family P2: Arithmetic Reconciliation (`p2_arithmetic.yaml`, `evaluators_p2.py`, 4 rules)

Validates BOQ line calculations, BOQ subtotals/totals (scoped by `table_id`), duplicate BOQ item codes, and schedule quantity rollups.

| Rule ID | Severity | Evaluator & Parameters | Clause Reference (`code` / `clause` / `edition`) | `verified` |
| --- | --- | --- | --- | --- |
| `P2-BOQ-LINE-ARITHMETIC` | `major` | `check_boq_line_arithmetic` (`rel_tolerance: 0.005`, `abs_tolerance_rs: 1.0`) | `DPR-ARITH` / BOQ Line Arithmetic / `Project` | `true` |
| `P2-BOQ-TOTAL-MISMATCH` | `major` | `check_boq_total` (`abs_tolerance_rs: 1.0`) | `DPR-ARITH` / BOQ Total Reconciliation / `Project` | `true` |
| `P2-BOQ-DUPLICATE-CODE` | `major` | `check_boq_duplicate_codes` | `DPR-ARITH` / BOQ Duplicate Item Code Check / `Project` | `true` |
| `P2-SCHEDULE-TOTAL-MISMATCH` | `major` | `check_schedule_total` (`abs_tolerance: 0.01`) | `DPR-ARITH` / Schedule Total Reconciliation / `Project` | `true` |

*Notes*: `check_boq_total` scopes line sums by `table_id` (from `fact.attrs["table_id"]` or supporting `Evidence.table_id`) to avoid false positives on multi-sheet BOQ workbooks. `check_boq_duplicate_codes` converts compatible units via `convert_to_unit` before comparing quantities. Unparseable numeric fields mark the fact `parse_failed` in `CoverageTracker`.

### 3.3 Family P3: Technical Design Parameter Bounds (`p3_technical.yaml`, `evaluators_p3.py`, 6 rules)

Checks proposed highway and structure design parameters against minimum or maximum bounds extracted from uploaded reference documents (`DocKind.reference`). Zero numeric thresholds are hardcoded in `p3_technical.yaml`.

| Rule ID | Severity | Bound & Unit | Default YAML `clause_ref` (`verified`) | Runtime Clause Verification |
| --- | --- | --- | --- | --- |
| `P3-TECH-CARRIAGEWAY-WIDTH` | `critical` | `min` (`m`) | `REF_PACK` / From Reference Fact / `Unverified` (`false`) | `true` if matched to reference fact; else `false` if only DPR-stated bound exists |
| `P3-TECH-DESIGN-SPEED` | `critical` | `min` (`kmph`) | `REF_PACK` / From Reference Fact / `Unverified` (`false`) | Same dynamic verification |
| `P3-TECH-VERTICAL-CLEARANCE` | `critical` | `min` (`m`) | `REF_PACK` / From Reference Fact / `Unverified` (`false`) | Same dynamic verification |
| `P3-TECH-GRADIENT-MAX` | `major` | `max` (`percent`) | `REF_PACK` / From Reference Fact / `Unverified` (`false`) | Same dynamic verification |
| `P3-TECH-SHOULDER-WIDTH` | `major` | `min` (`m`) | `REF_PACK` / From Reference Fact / `Unverified` (`false`) | Same dynamic verification |
| `P3-TECH-FREEBOARD-MIN` | `critical` | `min` (`m`) | `REF_PACK` / From Reference Fact / `Unverified` (`false`) | Same dynamic verification |

*Notes*: `check_design_param_bound` matches context attributes (`road_category`, `terrain`, `structure_type`) against reference facts without inventing thresholds. If no threshold is present in either the reference pack or the DPR fact itself, no observation is emitted. When a DPR-stated bound fails and its cited clause is absent from the reference pack, `ClauseRef.verified` remains `false` and the summary states `"clause to be verified against the current edition"`.

### 3.4 Family P4: DPR Completeness (`p4_completeness.yaml`, `evaluators_p4.py`, 2 rules)

Verifies that required and optional sections declared by reference specifications or the DPR Table of Contents (`in_toc`) appear in the DPR body.

| Rule ID | Severity | Evaluator | Clause Reference (`code` / `clause` / `edition`) | `verified` |
| --- | --- | --- | --- | --- |
| `P4-MISSING-REQUIRED-SECTION` | `major` | `check_required_sections` (`include_optional: false`) | `DPR-TOC` / DPR Completeness Check / `Project` | `true` |
| `P4-MISSING-OPTIONAL-SECTION` | `advisory` | `check_optional_sections` (`include_optional: true`) | `DPR-TOC` / Optional DPR Section Check / `Project` | `true` |

### 3.5 Family P5: Code Edition Drift (`p5_code_edition.yaml`, `evaluators_p5.py`, 1 rule)

Detects when a DPR cites an older IRC or MoRTH standard edition than the newest edition present in the uploaded reference pack.

| Rule ID | Severity | Evaluator | Clause Reference (`code` / `clause` / `edition`) | `verified` |
| --- | --- | --- | --- | --- |
| `P5-CODE-EDITION-DRIFT` | `advisory` | `check_code_edition_drift` | YAML: `REF_PACK` / Code Edition Comparison / `Reference` (`true`); observation emits the cited `ClauseRef` (`verified: true`) | `true` (scoped to editions in uploaded pack) |

---

## 4. Performance and Accuracy (Report Missing Live Sample Execution: `eval/report.md` Status is `skipped_no_sample`)

Values below are copied **verbatim** from [eval/report.md](../eval/report.md) without rounding or modification. Self-fixture unit-test runs are **not** accuracy measurements and are excluded from this section.

- **Generated at:** `2026-12-06T05:47:40.181776+00:00`
- **Status:** `skipped_no_sample`
- **Details:** Sample directory `E:\HACKATHON\NHAI\data\sample` was absent or empty when `eval/run_eval.py` ran; live seeded-pack evaluation has not yet executed. *(A sample archive `data/sample/NH753B Sagbara Netrang-20261206T055434Z-1-001.zip` was later added and awaits extraction and re-evaluation via `bash scripts/smoke.sh`.)*

### Summary Metrics (Copied Verbatim from `eval/report.md`)

| Metric | Value | Notes |
| --- | ---: | --- |
| Seeded errors | 0 | Ground-truth labelled defects |
| Observations emitted | 0 | Total observations returned by run |
| Matched (exact `rule_id`) | 0 | Strict rule-level match |
| Matched (fallback `category` + `severity`) | 0 | Explicitly labelled fallback |
| Misses | 0 | Seeded errors with no matching observation |
| False positives (for review) | 0 | Observations matching no seeded error |
| **Overall Recall** | **N/A** | Exact-only: N/A |
| **Precision** | **N/A** | Exact-only: N/A |

### Recall by Severity (Copied Verbatim from `eval/report.md`)

| Severity | Seeded | Matched (Exact) | Matched (Fallback) | Missed | Recall |
| --- | ---: | ---: | ---: | ---: | ---: |
| `critical` | 0 | 0 | 0 | 0 | N/A |
| `major` | 0 | 0 | 0 | 0 | N/A |
| `minor` | 0 | 0 | 0 | 0 | N/A |
| `advisory` | 0 | 0 | 0 | 0 | N/A |

---

## 5. Known Limitations

1. **OCR quality on scanned annexures**: `pdf_extract.py` uses `pytesseract` (requiring a local `tesseract` binary on `PATH`) or optional `PaddleOCR`. Low-contrast scans, skewed tables, or handwritten annotations reduce extraction recall, trigger `unreadable_scan` coverage gaps, and lower observation confidence to `medium`.
2. **DWG binary conversion dependency**: `ezdxf` reads `.dxf` files natively, whereas binary `.dwg` files require `ODAFileConverter` installed on `PATH`. When absent, `extract_dwg` emits a `dwg_conversion_needed` notice and cannot inspect CAD geometry or text layers.
3. **Clause verification scope**: `P3` and `P5` checks verify thresholds and editions solely against reference documents uploaded in the active run (`DocKind.reference`). Any IRC, MoRTH, or NHAI circular standard not present in the uploaded pack is marked `verified: false` (`to verify` manually by the officer).
4. **Sample size**: Live evaluation on the seeded sample pack has not yet completed (`eval/report.md` status: `skipped_no_sample`), and a single-corridor hackathon sample pack does not establish statistical generalization across all NHAI highway, bridge, tunnel, and hill-road DPR formats.
5. **PyMuPDF AGPL-3.0 licence**: `pymupdf` (`fitz`) is licensed under GNU AGPL-3.0; see Section 6 for licensing options and the repository decision.
6. **Current workspace integration gaps**: `pipeline/explain` and `pipeline/report` currently raise `NotImplementedError`; `app/api/observations.py` accepts `actor_name`/`actor_role` from the request body as a demo auth stub; `src/types/api.ts` awaits `npm run gen:types` against a live backend.

---

## 6. Licensing Options and Decision

Because `README.md` initially proposed MIT while the backend imports `pymupdf` (`PyMuPDF`, licensed under **GNU AGPL-3.0**, flagged in [CONTRACT.md](../CONTRACT.md) §2), two licensing options exist:

- **Option 1 — GNU AGPL-3.0 for the combined application**: Licence the repository and combined deliverable under **GNU AGPL-3.0** as long as `pymupdf` remains a direct dependency in `pipeline/ingest`, `pipeline/render`, and `pipeline/extract`. This satisfies PyMuPDF's strong copyleft requirements for both distribution and networked server operation.
- **Option 2 — MIT License for original code (conditional on dependency replacement or commercial licence)**: Licence original project source code under **MIT**, which is only legally consistent for deployment/distribution if `pymupdf` is either (a) replaced by permissive PDF libraries (`pypdfium2` Apache-2.0/BSD + `pdfplumber` MIT + `pypdf` BSD) or (b) covered by a commercial PyMuPDF licence purchased from Artifex.

**Decision**: Adopt **GNU AGPL-3.0** (Option 1) for the current repository and hackathon prototype, aligned with root [LICENSE](../LICENSE) and [README.md](../README.md). If NHAI procurement or downstream integrators require a permissive MIT codebase (Option 2), replace `pymupdf` with `pypdfium2` + `pdfplumber` or procure a commercial Artifex PyMuPDF licence before deployment.

---

## 7. Further Development

1. **Revision closure tracker**: Compare revised DPR submissions (`v2`) against prior `accepted` or `overridden` observations by structure ID and rule ID to track closed vs unresolved items (`COULD` item in `CONTRACT.md`).
2. **Benchmark outlier screening**: Screen BOQ unit rates, per-km earthwork/pavement quantities, and bridge cost-per-square-metre against historical NHAI DPR benchmarks (`to verify` against NHAI standard data book / SoR norms).
3. **DSC signing**: Replace the demo actor-role selector with Digital Signature Certificate (DSC) PKI verification on officer decisions and exported PDF appraisal annexures (`to verify` against CCA / e-Sign standards).
4. **e-Office integration**: Push signed PDF/XLSX appraisal annexures and audit summaries directly into NIC e-Office noting/file workflows (`to verify` API availability with NIC / NHAI IT).
5. **Hindi UI and bilingual OCR**: Add Hindi (`hi`) language packs for Tesseract/PaddleOCR on land-acquisition and revenue annexures alongside a bilingual English/Hindi officer workbench toggle.
