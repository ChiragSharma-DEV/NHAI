# 3-Minute Demo Script — DPR Review Assistant (NHAI Hackathon 8.0)

**Total duration**: 3 minutes (180 seconds)  
**Opening rule**: Open directly on a **cross-document finding** reconciling **Schedule against Drawing or BOQ** (`P1-*` rule) in the **Workbench** view so the rendered page highlight appears immediately. **Audit** and **Export** steps follow after the evidence inspection and officer decision gate.

> **Sample restriction**: Demo runs use local `data/sample/` files strictly for NHAI Hackathon 8.0 evaluation; per the Hackathon Notice, sample DPR material is not shared or published outside the hackathon.

---

## Pre-Demo Startup Commands

From the repository root (`NHAI/`):

```bash
# Unified launch (Git Bash / WSL): starts backend on 8000 and frontend on 5173
bash scripts/dev.sh
```

Or in two PowerShell terminals:

```powershell
# Terminal 1: Start FastAPI backend on port 8000
cd backend
uvicorn app.main:app --reload --port 8000

# Terminal 2: Start React frontend on port 5173 (live API mode)
cd frontend
$env:VITE_USE_MOCKS="false"
npm run dev
```

Open `http://localhost:5173/runs/<RUN_ID>/workbench` (or `http://localhost:5173` with `VITE_USE_MOCKS=true` for mock demo mode).

---

## 3-Minute Click Path

### 0:00 – 0:45 | Opening: Cross-Document Finding with Live Page Highlight (Schedule vs Drawing / BOQ)
- **Screen**: Workbench 3-pane layout (`Observations` queue on left, `ObservationDetail` in centre, `PageViewer` on right).
- **Click**: Select a **Cross-Document** (`Cross-Doc`) observation reconciling the **Technical Schedule against Drawing or BOQ** (e.g., `P1-STRUCT-MISSING-IN-DRAWING`, `P1-COUNT-MISMATCH`, or `P1-SPAN-DIM-MISMATCH`).
- **Show**:
  - `PageViewer` opens directly to the cited Schedule page (1-based) and highlights the exact extracted row bounding box (`[x0, y0, x1, y1]`) while dimming non-selected boxes on the page.
  - Click the second `EV-...` pill on the finding to jump `PageViewer` to the corresponding Drawing/BOQ or DPR evidence reference (`Expected vs Found`).
  - Point out `AI-generated, pending officer review` (`ai_generated = true`), rule ID, and clause reference status (`verified` or `clause to be verified`).
- **Talk track**: *"We open on a cross-document discrepancy between the technical schedule and the drawing or BOQ. Every finding is anchored to exact page coordinates or spreadsheet rows."*

### 0:45 – 1:15 | Cross-Document Reconciliation Matrix
- **Click**: Select **Reconciliation** in the top navigation bar (`/runs/<RUN_ID>/reconciliation`).
- **Show**: Structure and BOQ reconciliation table displaying `Match`, `Mismatch`, and `Missing in Source` statuses across Schedule, Drawing, DPR Text, and BOQ documents.
- **Click**: Return to **Workbench** via the top navigation bar.

### 1:15 – 1:55 | Human-in-the-Loop Decision Gate & Precedents
- **Click**: Confirm header role selector (`Acting as`) is set to **Analyst**.
- **Action**: Select an open **Critical** cross-document observation (e.g., `P1-STRUCT-MISSING-IN-DRAWING`).
- **Show**:
  - Decision controls (`Accept`, `Reject`, `Override`) are locked for non-approvers on `critical` items with an inline notice (`Approver` role required; API enforces `403 FORBIDDEN`).
- **Click**: Switch `Acting as` to **Approver**.
- **Action**: Click **Override** (`O`), choose new severity `Major`, enter a reason of at least 10 characters (e.g., `"Verified site alignment note; downgrade pending revised GAD."`), and submit.
- **Show**: Status transitions to `Overridden`, and the **Precedents** card lists matched historical decisions (`rule_id + structure_type` or `rule_id`).
- **Action**: Select a `Major` BOQ/Schedule item and click **Accept** (`A`).

### 1:55 – 2:25 | Tamper-Evident Audit Ledger & Verify Action
- **Click**: Open **Audit** in the top navigation bar (`/audit`).
- **Click**: Click **Verify Chain** (`POST /api/audit/verify`).
- **Show**: Green chain-status banner confirming `chain_valid: true` across sequential `AUD-<seq>` entries (`prev_hash` -> SHA-256 `hash`), including the decisions just recorded.
- **Optional tamper check (CLI)**: Show that modifying one row in `backend/storage/app.db` causes **Verify Chain** to return `chain_valid: false` with the exact `first_broken_seq`.

### 2:25 – 3:00 | Coverage Certificate & PDF / XLSX Annexure Export
- **Click**: Open **Coverage** in the top navigation bar (`/runs/<RUN_ID>/coverage`).
- **Show**: Overall coverage percentage, per-document breakdown (`checked / total`), rule-by-unit-kind heatmap, and the **Unchecked** list grouped by `unchecked_reason` (`unreadable_scan`, `parse_failed`, `no_applicable_rule`, `out_of_scope`).
- **Click**: Open **Export** in the top navigation bar (`/runs/<RUN_ID>/export`), then click **Export PDF** and **Export XLSX** (`GET /api/runs/{run_id}/export?format=pdf|xlsx`).
- **Show**: Downloaded `DPR_review_<run_short_id>.pdf` and `DPR_review_<run_short_id>.xlsx` containing observations, evidence citations, officer decisions, and the coverage certificate.

---

## Fallback Plan (Pre-Recorded Clip + Exact CLI Commands)

If a live UI server cannot be used during judging:

1. **Pre-recorded fallback clip**:
   - Play `submission/demo/demo_fallback.mp4` (see [submission/demo/README.md](demo/README.md) and [submission/OPEN_ITEMS.md](OPEN_ITEMS.md)).
2. **Offline UI Mock Mode (no backend required)**:
   ```powershell
   cd frontend
   $env:VITE_USE_MOCKS="true"
   npm run dev
   ```
   Open `http://localhost:5173` and follow the same click path starting on the cross-document observation in `Workbench` (`MSW` handlers in `frontend/src/mocks/`).
3. **API CLI Fallback (verify backend directly on port 8000)**:
   ```powershell
   # Health check & E2E smoke test
   Invoke-RestMethod http://localhost:8000/api/health

   # Create run, upload pack, trigger processing
   $run = Invoke-RestMethod -Method Post http://localhost:8000/api/runs -ContentType "application/json" -Body '{"name":"Demo Run"}'
   curl.exe -X POST "http://localhost:8000/api/runs/$($run.id)/documents" -F "files=@data/sample/<schedule_or_dpr_file>"
   Invoke-RestMethod -Method Post "http://localhost:8000/api/runs/$($run.id)/process"

   # Inspect cross-document observations, coverage, verify audit chain, and export annexures
   Invoke-RestMethod "http://localhost:8000/api/runs/$($run.id)/observations?category=cross_document"
   Invoke-RestMethod "http://localhost:8000/api/runs/$($run.id)/coverage"
   Invoke-RestMethod -Method Post http://localhost:8000/api/audit/verify
   curl.exe -o "DPR_review.pdf"  "http://localhost:8000/api/runs/$($run.id)/export?format=pdf"
   curl.exe -o "DPR_review.xlsx" "http://localhost:8000/api/runs/$($run.id)/export?format=xlsx"
   ```
4. **Tamper-check CLI demonstration (on a copy of `app.db`)**:
   ```powershell
   python -c "import sqlite3; c=sqlite3.connect('backend/storage/app.db'); c.execute('UPDATE audit_entries SET action=\"tampered\" WHERE seq=1'); c.commit()"
   Invoke-RestMethod -Method Post http://localhost:8000/api/audit/verify
   ```
