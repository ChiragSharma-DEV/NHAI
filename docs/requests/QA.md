# QA Cross-Agent Defect & Triage Requests (`docs/requests/QA.md`)

All defects below were observed directly from running `pytest`, `scripts/smoke.sh`, and `eval/run_eval.py` against a temporary synthetic DPR fixture (because `data/sample/` is currently empty).

---

## 1. `[REP]` Implement `pipeline.explain.enrich` and `pipeline.report.build_annexure`

- **Severity:** Blocker for E2E & Demo
- **Observed:**
  - `backend/pipeline/explain/__init__.py` raises `NotImplementedError("pipeline.explain.enrich not implemented yet")`, causing `process_run` to log `warnings: ["explain stage skipped: ..."]`.
  - `backend/pipeline/report/__init__.py` raises `NotImplementedError("pipeline.report.build_annexure not implemented yet")`, causing `GET /api/runs/{run_id}/export?format=pdf` and `?format=xlsx` to return `501 NOT_IMPLEMENTED`.
- **Impact:** `backend/tests/e2e/test_smoke.py` will fail on PDF/XLSX export verification once `data/sample/` is present.
- **Minimal reproduction:**
  ```bash
  python -c "import sys; sys.path.insert(0, 'backend'); from pipeline.report import build_annexure; from app.schemas import Run, RunStatus, CoverageSummary; build_annexure(Run(id='RUN-00000001', name='t', status=RunStatus.ready, created_at='2026-01-01T00:00:00Z'), [], CoverageSummary(total=0, checked=0, percent=0.0), {}, 'pdf')"
  ```

---

## 2. `[EXT]` Attach `doc_kind` to extracted `Evidence.attrs` / `Fact.attrs` and `total_type="boq"` on BOQ totals

- **Severity:** High (causes false positives and missed BOQ/code-edition checks)
- **Observed:**
  - `extract_pdf` and `extract_xlsx` do not set `attrs["doc_kind"] = kind.value` on emitted `Evidence` or `Fact` objects.
  - `pipeline/graph/builder.py:infer_doc_role_for_fact` falls back to `ev.source`:
    - Schedule PDFs without ruled tables (`source="text"`) are misclassified as `"text"` instead of `"schedule"`, causing false-positive `P1-STRUCT-MISSING-IN-SCHEDULE` observations.
    - Reference PDFs (`DocKind.reference`) are misclassified as `"text"` instead of `"reference"`, so `P5-CODE-EDITION-DRIFT` sees zero reference standards.
    - BOQ `total` rows in `extract/tables.py` (e.g., `"Sub Total Earthwork"`, `"Grand Total"`) lack `attrs["total_type"] = "boq"` and `attrs["doc_kind"] = "boq"`, so `infer_doc_role_for_fact` classifies them as `"schedule"` instead of `"boq"`, causing `P2-BOQ-TOTAL-MISMATCH` (`ERR-002`) to miss.
- **Minimal reproduction:**
  ```bash
  python -c "import sys, tempfile; from pathlib import Path; sys.path.insert(0, 'backend'); from eval.test_eval_tooling import _build_synthetic_sample; from pipeline.extract import extract_document; from app.schemas import DocKind; td=Path(tempfile.mkdtemp()); _build_synthetic_sample(td); facts, _ = extract_document(td/'IRC_SP_84_2019.pdf', 'DOC-1', DocKind.reference); print('has_doc_kind:', any('doc_kind' in f.attrs for f in facts))"
  ```

---

## 3. `[EXT]` Extract narrative `clause_ref`, `span`, structure-count `quantity`, and line-associated `structure_id` on `chainage` facts in `pdf_extract.py`

- **Severity:** High (4 of 9 seeded error types missed on synthetic DPR pack)
- **Observed:** When running `extract_document` on a DPR report PDF containing realistic narrative sentences:
  - `chainage` facts from prose do not link `attrs["structure_id"]` when a structure ID appears on the same line -> `P1-CHAINAGE-MISMATCH` (`ERR-005`) missed.
  - Narrative structure counts (e.g. `"12 Hume Pipe Culverts"`) emit no `quantity` facts -> `P1-COUNT-MISMATCH` (`ERR-006`) missed.
  - Narrative spans (e.g. `"Major Bridge MJB-01 ... has span arrangement 3 x 25 m"`) emit no `span` facts -> `P1-SPAN-DIM-MISMATCH` (`ERR-007`) missed.
  - `_emit_text_line_facts` only emits `clause_ref` facts when `kind == DocKind.reference`, never for `DocKind.dpr_report` -> `P5-CODE-EDITION-DRIFT` (`ERR-008`) missed.
- **Minimal reproduction:**
  ```bash
  python -c "import sys, tempfile; from pathlib import Path; sys.path.insert(0, 'backend'); from eval.test_eval_tooling import _build_synthetic_sample; from pipeline.extract import extract_document; from app.schemas import DocKind; td=Path(tempfile.mkdtemp()); _build_synthetic_sample(td); facts, _ = extract_document(td/'NH44_DPR_Main_Report.pdf', 'DOC-1', DocKind.dpr_report); print('kinds:', sorted({f.kind for f in facts}))"
  ```

---

## 4. `[CHK]` Align BOQ multi-sheet subtotal filtering (`table_id` vs `boq_section`) and add unit mismatch rule

- **Severity:** Medium (causes missed `unit_mismatch` and potential multi-sheet BOQ total false positives)
- **Observed:**
  - `backend/pipeline/checks/evaluators_p2.py` (`check_boq_total`) filters lines by `tf.attrs.get("boq_section")`, whereas `backend/pipeline/extract/tables.py` sets `attrs["table_id"]` (sheet name) and never sets `boq_section`. On multi-sheet XLSX BOQs with per-sheet subtotals, `check_boq_total` compares each sheet's subtotal against the sum of all sheets.
  - `backend/pipeline/rules/definitions/` has no rule for unit mismatch (`P1-UNIT-MISMATCH` or BOQ/schedule unit consistency), causing `ERR-003` (`unit_mismatch`) to miss.
- **Minimal reproduction:**
  ```bash
  python -c "import sys; sys.path.insert(0, 'backend'); from pathlib import Path; from pipeline.rules import load_rules; print([r.id for r in load_rules(Path('backend/pipeline/rules/definitions'))])"
  ```

---

## 5. `[FE]` Add Vitest test suite (`frontend/npm test` currently exits 1 with no test files)

- **Severity:** Low / Hygiene
- **Observed:** Running `npm test` in `frontend/` exits with code 1 (`No test files found`).
- **Minimal reproduction:**
  ```bash
  cd frontend && npm test
  ```
