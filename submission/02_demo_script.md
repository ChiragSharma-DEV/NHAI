# 3-Minute Demo Script — DPR Review Assistant (NHAI Hackathon 8.0)

**Total duration**: 3 minutes (180 seconds)  
**Opening rule**: Start directly on the **Workbench** view with an already-processed run open on an observation that renders a highlighted bounding box on the DPR/Schedule page.

---

## Pre-Demo Startup Commands

Run these commands from the repository root (`NHAI/`) before presenting:

```powershell
# Terminal 1: Start FastAPI backend on port 8000
cd backend
uvicorn app.main:app --reload --port 8000

# Terminal 2: Start React frontend on port 5173 (live API mode)
cd frontend
$env:VITE_USE_MOCKS="false"
npm run dev
```

*(When `scripts/dev.sh` is added by QA, `./scripts/dev.sh` will launch both servers together.)*

Open `http://localhost:5173/runs/<RUN_ID>/workbench` (or `http://localhost:5173` with `VITE_USE_MOCKS=true` if demonstrating offline UI mocks).

---

## 3-Minute Click Path

### 0:00 – 0:35 | Opening: Observation with Live Page Highlight
- **Screen**: Workbench 3-pane layout (`Observations` queue on left, `ObservationDetail` in centre, `PageViewer` on right).
- **Click**: Select the first **Critical** observation that links to a PDF/schedule bounding box (for example, a missing structure or design-parameter finding).
- **Show**:
  - `PageViewer` jumps automatically to the exact document and 1-based page number.
  - The cited `Evidence` bounding box (`[x0, y0, x1, y1]`) is highlighted, while non-selected boxes on the same page are dimmed.
  - Point out `AI Generated` (`ai_generated: true`), structured **Expected vs Found** values, and the cited `ClauseRef` badge (`verified` vs unverified warning).
- **Talk track**: *"Every observation is grounded in exact page coordinates or spreadsheet rows. Nothing is unattributed."*

### 0:35 – 1:10 | Cross-Document Evidence Jump & Reconciliation Matrix
- **Click**: Click the second `EV-...` pill on a cross-document observation (`P1-*`) to jump `PageViewer` between the Schedule page and the DPR Main Report page.
- **Click**: Open **Reconciliation** in the top navigation bar (`/runs/<RUN_ID>/reconciliation`).
- **Show**: Structure and BOQ reconciliation table showing `Match`, `Mismatch`, and `Missing in Source` statuses across uploaded documents.
- **Click**: Return to **Workbench** via the top navigation bar.

### 1:10 – 1:55 | Human-in-the-Loop Decision Gate & Precedents
- **Click**: In the header role selector, confirm role is set to **Analyst**.
- **Action**: Select an open **Critical** observation and attempt to click **Reject** or **Override** (or test via API).
- **Show**:
  - The UI locks decision controls on `critical` items for non-approvers and explains why (`Approver` role required; API enforces `403 FORBIDDEN`).
- **Click**: Switch the header role selector to **Approver**.
- **Action**: Select **Override** (`O`), choose new severity `Major`, enter a justification of at least 10 characters (e.g., `"Verified site constraint memo; downgrade pending revision."`), and submit.
- **Show**: Status updates to `Overridden`, and the **Precedents** panel displays matched prior decisions (`rule_id + structure_type` or `rule_id`).
- **Action**: Select a **Major** or **Minor** item and click **Accept** (`A`).

### 1:55 – 2:30 | Tamper-Evident Audit Ledger & Verify Action
- **Click**: Open **Audit** in the top navigation bar (`/audit`).
- **Click**: Click **Verify Chain** (`POST /api/audit/verify`).
- **Show**: Green status banner confirming `chain_valid: true` across sequential `AUD-<seq>` entries (`prev_hash` → SHA-256 `hash`).
- **Optional live tamper check (CLI)**: Show how modifying one row in `backend/storage/app.db` breaks the chain on the next **Verify Chain** click (`chain_valid: false`, reporting `first_broken_seq`).

### 2:30 – 3:00 | Coverage Certificate & Annexure Export
- **Click**: Open **Coverage** in the top navigation bar (`/runs/<RUN_ID>/coverage`).
- **Show**: Overall coverage percentage, per-document breakdown (`checked / total`), rule-by-unit-kind matrix, and explicit **Unchecked** list grouped by reason (`unreadable_scan`, `parse_failed`, `no_applicable_rule`, `out_of_scope`).
- **Click**: Open **Export** (`/runs/<RUN_ID>/export`), then click **Export PDF** and **Export XLSX** (`GET /api/runs/{run_id}/export?format=pdf|xlsx`).
- **Show**: Downloaded `DPR_review_<run_short_id>.pdf` and `DPR_review_<run_short_id>.xlsx` containing observations, evidence citations, officer decisions, and the coverage certificate.

---

## Fallback Plan (Pre-Recorded Clip + Exact CLI Commands)

If a live server or screen share fails during judging:

1. **Play pre-recorded fallback video**:
   - Location: `submission/demo/demo_fallback.mp4` (see [submission/demo/README.md](demo/README.md) and [submission/OPEN_ITEMS.md](OPEN_ITEMS.md) for recording status).
2. **UI Mock Fallback (zero backend required)**:
   ```powershell
   cd frontend
   $env:VITE_USE_MOCKS="true"
   npm run dev
   ```
   Open `http://localhost:5173` to run the full click path against the built-in MSW mock handlers (`frontend/src/mocks/`).
3. **API CLI Fallback (verify backend directly on port 8000)**:
   ```powershell
   # Health check
   Invoke-RestMethod http://localhost:8000/api/health

   # Create run, upload sample pack, trigger processing
   $run = Invoke-RestMethod -Method Post http://localhost:8000/api/runs -ContentType "application/json" -Body '{"name":"Demo Run"}'
   curl.exe -X POST "http://localhost:8000/api/runs/$($run.id)/documents" -F "files=@data/sample/technical_schedule.pdf"
   Invoke-RestMethod -Method Post "http://localhost:8000/api/runs/$($run.id)/process"

   # Inspect observations, coverage, and verify audit ledger
   Invoke-RestMethod "http://localhost:8000/api/runs/$($run.id)/observations"
   Invoke-RestMethod "http://localhost:8000/api/runs/$($run.id)/coverage"
   Invoke-RestMethod -Method Post http://localhost:8000/api/audit/verify

   # Download PDF & XLSX annexures
   curl.exe -o "DPR_review.pdf"  "http://localhost:8000/api/runs/$($run.id)/export?format=pdf"
   curl.exe -o "DPR_review.xlsx" "http://localhost:8000/api/runs/$($run.id)/export?format=xlsx"
   ```
4. **Tamper-check CLI demonstration (on a copy of `app.db`)**:
   ```powershell
   python -c "import sqlite3; c=sqlite3.connect('backend/storage/app.db'); c.execute('UPDATE audit_entries SET action=\"tampered\" WHERE seq=1'); c.commit()"
   Invoke-RestMethod -Method Post http://localhost:8000/api/audit/verify
   ```
