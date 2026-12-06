# Methodology — DPR Review Assistant

This document describes the engineering appraisal methodology implemented in the DPR Review Assistant. Every stage and rule corresponds directly to modules under `backend/` and `frontend/`.

## 1. Design Principles

1. **Evidence before prose**: Every finding links to one or more `Evidence` records (`EV-<doc_id>-<5 digits>`) carrying document ID, 1-based page number, normalized bounding box (`[x0, y0, x1, y1]` in `0..1` top-left origin) or table/sheet row index, and raw text.
2. **Deterministic rules, fixed severities**: Rule severity (`critical`, `major`, `minor`, `advisory`) is declared in YAML definitions (`backend/pipeline/rules/definitions/*.yaml`) and never altered by runtime heuristics.
3. **Zero ungrounded clauses or numbers**: Reference thresholds and clauses are extracted from uploaded reference documents (`DocKind.reference`). When a threshold or clause is absent from the uploaded reference pack, `ClauseRef.verified` is set to `false` and the summary states that verification is required. Explanation text may not introduce numbers, chainages, or structure IDs absent from structured inputs.
4. **Local-only processing**: All parsing, OCR, graph reconciliation, rule evaluation, and optional LLM explanation (`OLLAMA_URL`) run locally with no external cloud calls on DPR content.
5. **Human-in-the-loop sign-off**: All findings carry `ai_generated = true`. Officers inspect source highlights and record `accept`, `reject`, or `override` decisions in an append-only, SHA-256 hash-chained audit ledger.

## 2. Six-Stage Appraisal Pipeline

Orchestrated by `pipeline.run.process_run(run_id)`:

1. **Ingest (`pipeline.ingest.classify`)**:
   - Classifies uploaded files (`.pdf`, `.xlsx`, `.xlsm`, `.xls`, `.csv`, `.dxf`, `.dwg`, `.png`, `.jpg`, `.txt`) into `DocKind`: `dpr_report`, `schedule`, `drawing`, `boq`, `reference`, or `other`.
   - Uses extension routing (`.dxf`/`.dwg` → `drawing`; `.xlsx`/`.xlsm`/`.xls`/`.csv` → `boq`/`schedule`), filename patterns, and content keyword scoring across first sheets or first three PDF pages.
2. **Render (`pipeline.render.render_pages`)**:
   - Renders PDF pages at 150 DPI via PyMuPDF (`pymupdf`) and normalizes image inputs to PNG (`storage/pages/<doc_id>/<page_no>.png`), recording pixel dimensions (`PageInfo`).
3. **Extract & Normalize (`pipeline.extract`, `pipeline.normalize`)**:
   - **PDFs (`pdf_extract.py`)**: Extracts tables via `pdfplumber`, text spans via PyMuPDF, and falls back to local OCR (`pytesseract` or `PaddleOCR`) on pages with sparse text or unreadable scans. Emits `Evidence` (`source`: `text`, `table`, or `ocr`) and `Fact` records (`chainage`, `structure`, `span`, `dimension`, `quantity`, `unit`, `design_param`, `section`, `clause_ref`).
   - **Spreadsheets (`xlsx_extract.py`)**: Reads `.xlsx`/`.xlsm` via `openpyxl` (including merged-cell propagation) and `.csv` into `table_rows`, producing `boq_line`, `total`, `structure`, `quantity`, `span`, and `dimension` facts with `source="xlsx"`.
   - **CAD (`cad_extract.py`)**: Parses `TEXT` and `MTEXT` entities from `.dxf` via `ezdxf` (`source="dxf"`). Converts `.dwg` via `ODAFileConverter` when present on `PATH`; otherwise records a `dwg_conversion_needed` fact and evidence note.
   - **Normalization (`normalize/__init__.py`)**: Converts chainages (`KM 12+450` → `12450 m`), Indian numbers (`2,00,000` → `200000.0`, `1.5 Cr` → `15000000.0`), and engineering units (`cu.m` → `cum`, `sq.m` → `sqm`).
4. **Check & Coverage (`pipeline.graph`, `pipeline.rules`, `pipeline.checks`, `pipeline.coverage`)**:
   - Builds a NetworkX `MultiDiGraph` linking normalized `struct:<ID>` and `boq:<CODE>` nodes to document nodes via `in_schedule`, `in_text`, `in_drawing`, and `in_boq` edges.
   - Evaluates **19 YAML rules across five families** (`P1`: 6 Cross-Document, `P2`: 4 Arithmetic, `P3`: 6 Technical Bounds, `P4`: 2 Completeness, `P5`: 1 Code Edition Drift — counted via `pipeline.rules.load_rules`).
   - Emits deterministic `CoverageUnit` records (`schedule_row`, `chainage`, `boq_line`, `drawing_label`, `section`) marking each unit as checked (`rules_applied`) or unchecked with explicit `unchecked_reason` (`unreadable_scan`, `parse_failed`, `no_applicable_rule`, `out_of_scope`).
5. **Explain (`pipeline.explain.enrich`)**:
   - Enriches observations with plain-English summaries and suggested actions (local Ollama or deterministic template fallback; currently stubbed in `backend/pipeline/explain/__init__.py` pending REP completion).
6. **Persist (`pipeline.run`)**:
   - Stores `EvidenceRow`, `FactRow`, `ObservationRow`, `CoverageUnitRow`, severity counts, and `coverage_percent` in SQLite (`app.db`). Failed documents are marked `failed` without halting the run.

## 3. Officer Review, Precedent Memory, and Audit Integrity

- **Workbench review**: Officers filter observations by severity, status, category, or document and inspect linked evidence highlights in `PageViewer`.
- **Decision rules (`app/api/observations.py`)**:
  - `reject` and `override` require a `reason` of at least 10 characters (`400 VALIDATION`).
  - `override` requires `new_severity` (`400 VALIDATION`).
  - Any decision on a `critical` observation requires `actor_role = approver` (`403 FORBIDDEN` otherwise).
  - Decisions are single-shot; a second decision on the same observation returns `409 CONFLICT`.
- **Precedent memory (`pipeline/precedent/matcher.py`)**: Stores `(rule_id, structure_type, road_category)` for each decision and retrieves prior decisions matching `rule_id + structure_type` first, falling back to `rule_id` alone.
- **Audit ledger (`app/core/audit.py`)**: Serializes writes under `audit_write_lock` and computes `hash = SHA-256(prev_hash + canonical_json)`. `GET /api/audit` and `POST /api/audit/verify` recompute every link and report `chain_valid` and `first_broken_seq`.
