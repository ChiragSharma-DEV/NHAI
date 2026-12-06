# Cross-Agent Requests from CHK (`docs/requests/CHK.md`)

## 1. `[QA]` Drop the single-row `unit_mismatch` seed from `eval/seeded/`

- **Severity:** Medium (causes unavoidable miss in `eval/run_eval.py`)
- **Affected files (QA-owned):**
  - `eval/seeded/make_seeded.py` (`_UNIT_MISMATCH_MAP`, `unit_mismatch` injector)
  - `eval/seeded/ground_truth.schema.json`
  - `eval/seeded/README.md`
  - `eval/run_eval.py`
  - `eval/test_eval_tooling.py`
- **Reason:**
  1. `eval/seeded/make_seeded.py` injects `unit_mismatch` by mutating the unit cell on a single BOQ row in `boq.xlsx` (for example, `cum` -> `sqm` or `MT` -> `nos`) without any matching reference standard `Fact` or second BOQ document specifying the expected unit for that item code.
  2. Detecting that a single BOQ description (e.g., `"Bituminous Macadam"` or `"Earthwork"`) requires `cum` vs `sqm` without a reference specification would require hardcoding unverified domain heuristics/mappings in CHK, which violates `CONTRACT.md` §6.3 ("Never invent clause numbers, table values, thresholds or edition years. Take them from the reference documents in data/sample.") and causes false positives on valid BOQ items that legitimately use area or length units depending on specification.
  3. Note also that `make_seeded.py` labels `unit_mismatch` with `expected_rule_id="P1-UNIT-MISMATCH"` (`P1-*`) alongside `expected_category="arithmetic"`, whereas `P1` rules belong to `Category.cross_document`.
- **Requested change:**
  - Drop `unit_mismatch` from the seeded error set in `eval/seeded/` (reducing the seeded set from 9 to the 8 contract-aligned error types), OR replace it with a cross-document / duplicate-item unit conflict where the same BOQ `item_code` or `structure_id` appears with conflicting units across two facts.
