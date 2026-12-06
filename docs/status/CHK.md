# CHK Agent Status Report

## Status
Complete for the deterministic checks milestone. All owned modules (`backend/pipeline/checks/`, `backend/pipeline/rules/`, `backend/pipeline/rules/definitions/`, `backend/pipeline/graph/`, `backend/pipeline/coverage/`, `backend/tests/checks/`) are implemented and passing tests.

## What Works & How to Run
- **Entry point**: `pipeline.checks.run_all(facts, evidence_by_id, rules_dir, run_id) -> ChecksResult`
- **Rule loader**: `pipeline.rules.load_rules(rules_dir) -> list[Rule]`
- **Reconciliation graph**: `pipeline.graph.build_reconciliation_graph(facts, evidence_by_id) -> networkx.MultiDiGraph` (structure and BOQ item nodes; `in_schedule`, `in_text`, `in_drawing`, `in_boq` edges)
- **Coverage tracking**: `pipeline.coverage.build_coverage_units(...)` and `summarize_coverage(...)` emitting deterministic `CU-<document_id>-<5-digit>` units for `schedule_row`, `chainage`, `boq_line`, `drawing_label`, and `section`, with `checked + unchecked == total` per document.
- **BOQ multi-sheet subtotal filtering**: `check_boq_total` filters BOQ line items by `table_id` (read from `fact.attrs["table_id"]` or the supporting `Evidence.table_id`), not `boq_section`.
- **Run tests**:
  ```powershell
  cd backend
  python -m pytest tests/checks -v
  ```
  Result: **30 passed in 4.29s**, exit code `0`.

## Rule Count from YAML (Command-Generated)
Command run in `backend/`:
```powershell
python -c "from pathlib import Path; from collections import Counter; from pipeline.rules import load_rules; rules = load_rules(Path('pipeline/rules/definitions')); print('total_rules:', len(rules)); print('by_category:', dict(Counter(r.category.value for r in rules))); print('rule_ids:', [r.id for r in rules])"
```
Output:
```text
total_rules: 19
by_category: {'cross_document': 6, 'arithmetic': 4, 'technical': 6, 'completeness': 2, 'code_reference': 1}
rule_ids: ['P1-STRUCT-MISSING-IN-DRAWING', 'P1-STRUCT-MISSING-IN-TEXT', 'P1-STRUCT-MISSING-IN-SCHEDULE', 'P1-COUNT-MISMATCH', 'P1-SPAN-DIM-MISMATCH', 'P1-CHAINAGE-MISMATCH', 'P2-BOQ-LINE-ARITHMETIC', 'P2-BOQ-TOTAL-MISMATCH', 'P2-BOQ-DUPLICATE-CODE', 'P2-SCHEDULE-TOTAL-MISMATCH', 'P3-TECH-CARRIAGEWAY-WIDTH', 'P3-TECH-DESIGN-SPEED', 'P3-TECH-VERTICAL-CLEARANCE', 'P3-TECH-GRADIENT-MAX', 'P3-TECH-SHOULDER-WIDTH', 'P3-TECH-FREEBOARD-MIN', 'P4-MISSING-REQUIRED-SECTION', 'P4-MISSING-OPTIONAL-SECTION', 'P5-CODE-EDITION-DRIFT']
EXIT_CODE=0
```

### P1 — Cross-Document Reconciliation (`backend/pipeline/rules/definitions/p1_cross_document.yaml`)
| Rule ID | Severity | Evaluator | Purpose |
|---|---|---|---|
| `P1-STRUCT-MISSING-IN-DRAWING` | `critical` | `check_structure_missing_in_drawing` | Structure in schedule absent from drawings |
| `P1-STRUCT-MISSING-IN-TEXT` | `critical` | `check_structure_missing_in_text` | Structure in schedule absent from DPR text |
| `P1-STRUCT-MISSING-IN-SCHEDULE` | `critical` | `check_structure_missing_in_schedule` | Structure in drawings/text absent from schedule |
| `P1-COUNT-MISMATCH` | `major` | `check_count_mismatch` | Structure count mismatch per chainage or range (schedule vs text) |
| `P1-SPAN-DIM-MISMATCH` | `major` | `check_span_dimension_mismatch` | Span/dimension mismatch for same structure ID across documents (unit-normalized) |
| `P1-CHAINAGE-MISMATCH` | `minor` | `check_chainage_mismatch` | Chainage mismatch beyond `tolerance_m: 10` (labeled as a project parameter) |

### P2 — Arithmetic (`backend/pipeline/rules/definitions/p2_arithmetic.yaml`)
| Rule ID | Severity | Evaluator | Purpose |
|---|---|---|---|
| `P2-BOQ-LINE-ARITHMETIC` | `major` | `check_boq_line_arithmetic` | `amount == quantity * rate` within `max(0.5%, Rs 1)` |
| `P2-BOQ-TOTAL-MISMATCH` | `major` | `check_boq_total` | Sum of BOQ amounts (scoped by `table_id`) equals stated total within `Rs 1` |
| `P2-BOQ-DUPLICATE-CODE` | `major` | `check_boq_duplicate_codes` | Duplicate BOQ item codes with differing quantities |
| `P2-SCHEDULE-TOTAL-MISMATCH` | `major` | `check_schedule_total` | Schedule row quantities sum to stated schedule total where present |

### P3 — Technical Rules (`backend/pipeline/rules/definitions/p3_technical.yaml`)
Zero numeric thresholds are typed into `p3_technical.yaml`. Every P3 rule uses `check_design_param_bound`, which reads the threshold at runtime exclusively from a matching reference `Fact(kind="clause_ref")` (where `fact_roles[id] == "reference"`). When no matching reference `clause_ref` Fact is found, the rule emits **nothing**, with no default values or fallback thresholds.

| Rule ID | Severity | Evaluator | Threshold Source |
|---|---|---|---|
| `P3-TECH-CARRIAGEWAY-WIDTH` | `critical` | `check_design_param_bound` | Reference `Fact(kind="clause_ref")` matching `param_key` in `{carriageway_width, width_of_carriageway}` (matched on `road_category`, `terrain`) via `attrs["min_value"]` or `value` (`m`). Emits nothing if absent. |
| `P3-TECH-DESIGN-SPEED` | `critical` | `check_design_param_bound` | Reference `Fact(kind="clause_ref")` matching `param_key` in `{design_speed, ruling_design_speed}` (matched on `road_category`, `terrain`) via `attrs["min_value"]` or `value` (`kmph`). Emits nothing if absent. |
| `P3-TECH-VERTICAL-CLEARANCE` | `critical` | `check_design_param_bound` | Reference `Fact(kind="clause_ref")` matching `param_key` in `{vertical_clearance, min_vertical_clearance}` (matched on `structure_type`, `road_category`) via `attrs["min_value"]` or `value` (`m`). Emits nothing if absent. |
| `P3-TECH-GRADIENT-MAX` | `major` | `check_design_param_bound` | Reference `Fact(kind="clause_ref")` matching `param_key` in `{ruling_gradient, max_gradient, longitudinal_gradient}` (matched on `road_category`, `terrain`) via `attrs["max_value"]` or `value` (`percent`). Emits nothing if absent. |
| `P3-TECH-SHOULDER-WIDTH` | `major` | `check_design_param_bound` | Reference `Fact(kind="clause_ref")` matching `param_key` in `{paved_shoulder_width, shoulder_width}` (matched on `road_category`, `terrain`) via `attrs["min_value"]` or `value` (`m`). Emits nothing if absent. |
| `P3-TECH-FREEBOARD-MIN` | `critical` | `check_design_param_bound` | Reference `Fact(kind="clause_ref")` matching `param_key` in `{freeboard, min_freeboard}` (matched on `structure_type`) via `attrs["min_value"]` or `value` (`m`). Emits nothing if absent. |

### P4 — Completeness (`backend/pipeline/rules/definitions/p4_completeness.yaml`)
| Rule ID | Severity | Evaluator | Purpose |
|---|---|---|---|
| `P4-MISSING-REQUIRED-SECTION` | `major` | `check_required_sections` | Required sections from reference pack or DPR TOC absent from DPR body |
| `P4-MISSING-OPTIONAL-SECTION` | `advisory` | `check_optional_sections` | Optional sections from reference pack absent from DPR body |

### P5 — Code-Edition Drift (`backend/pipeline/rules/definitions/p5_code_edition.yaml`)
| Rule ID | Severity | Evaluator | Purpose |
|---|---|---|---|
| `P5-CODE-EDITION-DRIFT` | `advisory` | `check_code_edition_drift` | Cited IRC/MoRTH edition older than newest edition in reference facts |

## Rules Deferred / Cross-Agent Requests
- **`unit_mismatch` seed (`docs/requests/CHK.md`)**: QA's `eval/seeded/make_seeded.py` seeds a single-row BOQ unit mutation (`cum` -> `sqm`, etc.) expecting `P1-UNIT-MISMATCH`. No single-row BOQ unit heuristic rule was added because guessing expected units from BOQ descriptions without a reference specification or second BOQ source violates `CONTRACT.md` §6.3. Wrote `docs/requests/CHK.md` asking QA to drop the single-row `unit_mismatch` seed.
- **Pavement crust / MSA lookup, horizontal curve sight-distance / superelevation, and unit-rate outlier checks** are deferred: `data/sample/` is currently empty, so no IRC/MoRTH table thresholds exist in reference `Fact`s yet. Per `CONTRACT.md` §6.3, no table values or thresholds are invented in YAML or code.

## Clauses Still Unverified
- All 6 P3 rules declare placeholder `clause_ref` metadata in YAML (`code: REF_PACK`, `clause: From Reference Fact`, `edition: Unverified`, `verified: false`) so no clause or edition is hardcoded.
- At runtime, `check_design_param_bound` resolves `ClauseRef` (`code`, `clause`, `edition`, `verified`) and thresholds directly from matching reference `Fact(kind="clause_ref")` records. If the matched reference `clause_ref` fact has `verified=False` (or an unknown/unverified edition), `verified` stays `False` and the summary states `"clause to be verified against the current edition"`. If no matching reference `clause_ref` fact exists, the rule emits nothing.

## Self-Fixture Check (Not Accuracy)
- **Self-fixture regression check (`backend/tests/checks/fixtures/seeded_pack.py`)**: `13 / 13` seeded defects matched (`OBS-RUN-SEED0001-0001` through `OBS-RUN-SEED0001-0013`) in `test_seeded_fixture_exact_observations`, with 0 extra observations on the synthetic clean items.
  - Note: This is a **self-fixture check** against CHK's own synthetic fixture (`seeded_pack.py`), **not** an accuracy, precision, or recall benchmark. Real pipeline accuracy is measured independently by QA's `eval/run_eval.py`.
- **Number grounding**: verified via `test_seeded_fixture_no_ungrounded_numbers` that every number in every observation `summary` comes strictly from its input facts, evidence, or rule params.
- **Coverage invariant**: verified `checked + unchecked == total` per document, with all four `unchecked_reason` literals tested.
