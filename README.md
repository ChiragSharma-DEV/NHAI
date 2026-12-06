# DPR Review Assistant (NHAI Hackathon 8.0)

Local-first technical appraisal assistant for Detailed Project Reports (DPRs). It extracts facts with page-level and table-row evidence from PDF, XLSX, CSV, and DXF/DWG packs, reconciles structures and quantities across documents, runs deterministic engineering and arithmetic rules, and presents findings in an officer workbench with a tamper-evident audit ledger and PDF/XLSX annexure export.

> **Local-only guarantee**: Document content never leaves the host machine. Optional explanation enrichment uses a local Ollama instance (`OLLAMA_URL`) and falls back to deterministic templates when unreachable.

---

## Quick Setup (Under 10 Commands)

Prerequisites: **Python 3.11+**, **Node.js 20+**, and optionally **Tesseract OCR** (on `PATH`) for scanned PDFs and **ODAFileConverter** (on `PATH`) for `.dwg` conversion.

```powershell
# 1. Create and activate Python virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install backend dependencies (or use requirements.txt when added)
pip install fastapi uvicorn pydantic sqlalchemy pymupdf pdfplumber pytesseract openpyxl ezdxf rapidfuzz networkx reportlab pypdf pyyaml pillow httpx pytest ruff

# 3. Install frontend dependencies
cd frontend
npm install

# 4. Start backend API on port 8000 (from backend/)
cd ..\backend
uvicorn app.main:app --reload --port 8000

# 5. In a second terminal, start frontend UI on port 5173 (from frontend/)
cd frontend
$env:VITE_USE_MOCKS="false"
npm run dev
```

Open `http://localhost:5173` in a browser. API docs are at `http://localhost:8000/docs`.

> **Mock mode**: To preview the frontend UI without a running backend, set `VITE_USE_MOCKS=true` (see [frontend/.env.example](frontend/.env.example)) and run `npm run dev`.

### Environment Variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `DPR_STORAGE` | `backend/storage` | Runtime storage for `uploads/`, `pages/`, `exports/`, and `app.db` |
| `OLLAMA_URL` | `http://localhost:11434` | Local Ollama endpoint for optional explanation enrichment |
| `OLLAMA_MODEL` | unset | Ollama model name; if unset or unreachable, template mode is used |
| `VITE_USE_MOCKS` | `true` (in `.env.example`) | Set `false` in `frontend/` to connect to the FastAPI backend on port 8000 |

### Verification Commands

```powershell
# Backend tests (from backend/)
pytest -q

# Frontend tests and typecheck (from frontend/)
npm test
npm run lint
```

---

## Data Placement and Usage Restriction

Place the organisers' sample DPR pack under `data/sample/` (not committed to git):

```text
data/
  sample/
    <DPR report PDFs, Schedule PDFs/XLSX, BOQ XLSX, DXF/DWG drawings, IRC/MoRTH reference PDFs>
```

- `data/`, `backend/storage/`, and `eval/seeded/ground_truth.json` are excluded in [.gitignore](.gitignore).
- **Never commit sample DPR files or excerpts outside permitted evidence snippets.**
- **Restriction notice**: The sample DPR pack and reference material provided for NHAI Hackathon 8.0 are used strictly for evaluation within this hackathon in accordance with the organisers' terms.

---

## Repository Layout and Owned Modules

Defined in [CONTRACT.md](CONTRACT.md):

| Path | Owner | Responsibility |
| --- | --- | --- |
| `CONTRACT.md`, `.gitignore` | `LEAD` | Architecture contract, schemas, scope lock, ignore rules |
| `backend/app/main.py`, `api/`, `core/`, `models/`, `schemas.py` | `API` (schemas created by `LEAD`) | FastAPI endpoints, SQLite persistence, SHA-256 audit ledger, error envelope |
| `backend/pipeline/run.py`, `backend/pipeline/precedent/` | `API` | Six-stage run orchestrator and precedent matching (`rule_id + structure_type`) |
| `backend/pipeline/ingest/`, `extract/`, `normalize/`, `render/` | `EXT` | File classification, PDF/XLSX/CSV/DXF/DWG extraction, unit/chainage normalization, PNG rendering |
| `backend/pipeline/checks/`, `rules/definitions/`, `graph/`, `coverage/` | `CHK` | NetworkX reconciliation graph, 15 YAML rules across 5 families, coverage certificate |
| `backend/pipeline/explain/`, `report/` | `REP` | Explanation enrichment and PDF/XLSX annexure generation |
| `frontend/` | `FE` | React 18 + Vite + Tailwind + shadcn/ui appraisal workbench and viewers |
| `eval/`, `scripts/` | `QA` | Seeded evaluation harness, `eval/report.md`, `scripts/dev.sh`, `scripts/smoke.sh` |
| `README.md`, `docs/` (except `status/` & `requests/`), `submission/` | `DOC` | Documentation, concept note, demo script, sample outputs index, technical docs |

---

## Documentation and Submission Package

- [CONTRACT.md](CONTRACT.md) — Canonical API, pipeline, and schema contract
- [docs/problem.md](docs/problem.md) — Locked requirements and problem framing
- [docs/methodology.md](docs/methodology.md) — End-to-end extraction, reconciliation, and review methodology
- [submission/README.md](submission/README.md) — Index of all five hackathon deliverables and their status
- [submission/OPEN_ITEMS.md](submission/OPEN_ITEMS.md) — Remaining cross-agent items open prior to final packaging

---

## Licence

**Project code**: Proposed **MIT License** for original source code developed for NHAI Hackathon 8.0 (no `LICENSE` file has been added yet pending team/organiser confirmation; see [submission/OPEN_ITEMS.md](submission/OPEN_ITEMS.md)).

**Third-party procurement notice (PyMuPDF)**: The backend PDF text and page-rendering layer uses **PyMuPDF (`pymupdf`)**, which is distributed under **AGPL-3.0** (unless a commercial licence is obtained from Artifex). Before deploying or distributing this software as a networked service outside hackathon evaluation, procurement must either acquire a commercial PyMuPDF licence or swap PDF rendering/text extraction to permissive alternatives such as `pdfium` / `pypdf` + `pdfplumber`.
