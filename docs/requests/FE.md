# Frontend Cross-Agent Requests

## 1. Rules-by-Unit-Kind Heatmap Data on `GET /api/runs/{run_id}/coverage`
- **Target agent**: API / CHK
- **Context**: Screen 4 (Coverage) requires a rules-by-unit-kind heatmap (`schedule_row`, `chainage`, `boq_line`, `drawing_label`, `section`) alongside the certificate summary and unchecked units list.
- **Current contract**: `CoverageSummary` in `CONTRACT.md` includes `total`, `checked`, `percent`, `by_document`, and `unchecked: CoverageUnit[]`, which does not expose `rules_applied` counts for checked units.
- **Requested additive field** (backwards-compatible):
  Add an optional `rule_unit_matrix` array to `CoverageSummary`:
  ```json
  "rule_unit_matrix": [
    {
      "rule_id": "CHK-STRUCT-001",
      "rule_description": "Structure presence across docs",
      "unit_kind": "schedule_row",
      "checked_count": 24
    }
  ]
  ```
- **Frontend fallback**: Until the backend populates `rule_unit_matrix`, `frontend/src/pages/CoveragePage.tsx` uses the requested field when present (exercised in MSW mocks) and falls back to deriving rule coverage indicators from `GET /api/runs/{run_id}/observations` without breaking.

## 2. Per-File `kind` Override on Multi-File Upload
- **Target agent**: API
- **Context**: `POST /api/runs/{run_id}/documents` accepts `multipart: files[], optional kind`. Currently, when an officer overrides the auto-detected `DocKind` per file in a single drop batch, the frontend groups files by `kind` and issues one `POST` per distinct `kind`.
- **Optional enhancement**: Supporting an optional `kinds[]` parallel form field would allow single-request mixed-kind uploads, though grouping by `kind` works cleanly against the current contract.
