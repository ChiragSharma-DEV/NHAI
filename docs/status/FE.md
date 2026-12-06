# Frontend Status Report (`FE`)

## What Works
- **App Shell & Role Context (`frontend/src/components/AppShell.tsx`, `frontend/src/state/app-context.tsx`)**:
  - Top bar with active run selector, `RunStatusChip`, primary navigation (`Runs`, `Workbench`, `Reconciliation`, `Coverage`, `Audit`, `Export`), mock indicator (`MockMarker` when `VITE_USE_MOCKS=true`), and `"Acting as"` role selector (`analyst`, `principal_expert`, `approver`) persisted in `localStorage` and sent as `actor_role` on decisions.
  - Local bundled `IBM Plex Sans` and `IBM Plex Mono` fonts (`@fontsource/ibm-plex-sans`, `@fontsource/ibm-plex-mono`) and custom calm slate/cobalt theme in `frontend/src/index.css` (respects `prefers-reduced-motion`).
- **Screen 1 — Runs (`frontend/src/pages/RunsPage.tsx`)**:
  - Create run (`POST /api/runs`), drag-and-drop multi-file upload with filename-based `detectDocKindFromFilename` auto-detection and per-file `DocKind` override (`POST /api/runs/{run_id}/documents`), trigger processing (`POST /api/runs/{run_id}/process`), and live progress polling (`GET /api/runs/{run_id}`).
- **Screen 2 — Officer Workbench (`frontend/src/pages/WorkbenchPage.tsx`)**:
  - Three resizable panes via `react-resizable-panels`.
  - **Left (`ObservationQueue.tsx`)**: Observations grouped by severity (`critical`, `major`, `minor`, `advisory`) with counts in headers, filter chips for severity, status, and category, precedent count indicator, and keyboard shortcuts (`J`/`K` move, `A` accept, `R` reject, `O` override).
  - **Centre (`PageViewer.tsx`)**: Renders `/api/documents/{doc_id}/pages/{page_no}.png`, scales normalized `[x0, y0, x1, y1]` bounding boxes via `scaleNormalizedBbox` into an SVG overlay (selected observation evidence highlighted, remaining page evidence dimmed), zoom/fit-width controls, page navigation, and bottom citation metadata strip for tabular/non-spatial evidence.
  - **Right (`ObservationDetail.tsx`)**: Severity icon + label badge, `"AI-generated, pending officer review"` notice, Expected vs Found table with clickable evidence jump links, clause references with `"clause to be verified"` badge when `verified === false`, suggested action, precedent card (`GET /api/observations/{obs_id}/precedents`), and officer decision form (`validateDecisionForm` requiring >=10 character reason for reject/override, `new_severity` for override, and disabling critical item controls with tooltip + inline notice unless acting as `approver`).
- **Screen 3 — Reconciliation (`frontend/src/pages/ReconciliationPage.tsx`)**:
  - Displays `GET /api/runs/{run_id}/reconciliation` with `match`, `mismatch`, and `missing_in_source` badges, status filters, search, and direct links to inspect cited evidence in the Workbench.
- **Screen 4 — Coverage (`frontend/src/pages/CoveragePage.tsx`)**:
  - Displays `GET /api/runs/{run_id}/coverage` certificate summary, per-document breakdown, unchecked units grouped by `unchecked_reason`, and a rules-by-unit-kind heatmap (`rule_unit_matrix` with observation-derived fallback when backend omits `rule_unit_matrix`).
- **Screen 5 — Audit (`frontend/src/pages/AuditPage.tsx`)**:
  - Displays `GET /api/audit` entries table, chain status banner, and `Verify Chain` button (`POST /api/audit/verify`).
- **Screen 6 — Export (`frontend/src/pages/ExportPage.tsx`, `frontend/src/components/ExportActions.tsx`)**:
  - PDF and XLSX download actions (`GET /api/runs/{run_id}/export?format=pdf|xlsx`) available both in the Workbench header and on `/export`.
- **MSW Mock Layer (`frontend/src/mocks/`)**:
  - Stateful mock API handlers serving 3 documents, 14 observations across all 4 severities, 2 observations with precedents, coverage summary with `rule_unit_matrix`, reconciliation matrix, 6-entry audit chain, and dynamic `OffscreenCanvas` PNG page rendering aligned with mock evidence bounding boxes.
- **Error, Loading, Empty States (`frontend/src/components/StateViews.tsx`)**:
  - Every screen renders loading skeletons, empty-state guidance, and structured `ErrorResponse` envelopes (`code`, `message`, `details`).

## How to Run
From `frontend/`:
1. Install dependencies:
   `npm install`
2. Run with MSW mocks (`VITE_USE_MOCKS=true`):
   - PowerShell: `$env:VITE_USE_MOCKS="true"; npm run dev`
   - Bash: `VITE_USE_MOCKS=true npm run dev`
3. Run against real FastAPI backend on `http://localhost:8000` (proxied via Vite `/api`):
   - PowerShell: `$env:VITE_USE_MOCKS="false"; npm run dev`
   - Bash: `VITE_USE_MOCKS=false npm run dev`
4. Regenerate TypeScript API types once backend `/openapi.json` is live:
   `npm run gen:types`
5. Run tests and production build:
   `npm test` (3 test files, 18 tests passing)
   `npm run build` (`tsc -b && vite build`, passing with 0 errors)

## Known Gaps
- `src/types/api.ts` is hand-synced with `CONTRACT.md`; `npm run gen:types` has not been run yet because the backend server is not running in this worktree.
- Real-backend integration has not been executed end-to-end yet (tested via MSW Node/browser mocks; Vite dev proxy verified to start cleanly with `VITE_USE_MOCKS=false`).
- Cross-agent API request logged in `docs/requests/FE.md` for `rule_unit_matrix` on `GET /api/runs/{run_id}/coverage` (the Coverage screen falls back to observation-derived counts until added).
