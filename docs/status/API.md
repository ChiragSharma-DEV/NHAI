# Agent Status Report: API (`BACKEND-CORE`)

## What Works
- **FastAPI service** (`backend/app/main.py`) with CORS enabled for `http://localhost:5173`, unified `Error` JSON responses (`NOT_FOUND`, `VALIDATION`, `FORBIDDEN`, `CONFLICT`, `PAYLOAD_TOO_LARGE`, `PIPELINE_FAILED`, `NOT_IMPLEMENTED`), and health endpoints at `GET /health` and `GET /api/health`.
- **Canonical Pydantic v2 schemas** (`backend/app/schemas.py`) matching `CONTRACT.md` section 3.
- **SQLite persistence** (`backend/app/models/db.py`, `backend/app/models/tables.py`) via SQLAlchemy 2.0 with WAL mode and JSON columns for nested structures, auto-creating tables and storage directories on startup.
- **Document upload & page serving**:
  - `POST /api/runs/{run_id}/documents` streams files in 1 MB chunks to `storage/uploads/<run_id>/`, computes SHA-256, rejects files over 200 MB (`413 PAYLOAD_TOO_LARGE`), restricts extensions to `pdf, xlsx, xls, csv, dxf, dwg, png, jpg, txt` (`400 VALIDATION`), and classifies via `pipeline.ingest.classify` unless `kind` is supplied (falling back to `other` if unimplemented).
  - `GET /api/documents/{doc_id}/pages/{page_no}.png` serves PNGs from `storage/pages/<doc_id>/` or returns `404 NOT_FOUND`.
- **Background pipeline orchestration** (`backend/pipeline/run.py`):
  - `POST /api/runs/{run_id}/process` spawns `process_run(run_id)` in a background thread and returns `202` with the `Run`.
  - Executes `ingest`, `render`, `extract`, `check`, `explain`, `persist` in order, updating `Run.progress` at each stage.
  - Catches `NotImplementedError` (or missing stage modules) as warnings in `Run.warnings` and continues; marks per-document failures as `failed` and continues; finishes `ready` if any output exists else `failed`, and guarantees a run is never left in `processing`.
- **Decision workflow & role enforcement** (`backend/app/api/observations.py`):
  - `accept -> accepted`, `reject -> rejected`, `override -> overridden`.
  - Enforces minimum 10-character `reason` on `reject`/`override` (`400 VALIDATION`), `new_severity` on `override` (`400 VALIDATION`), `actor_role == "approver"` for changes to `critical` observations (`403 FORBIDDEN`), and single-decision immutability (`409 CONFLICT`).
- **Tamper-evident audit ledger** (`backend/app/core/audit.py`, `backend/app/api/audit.py`):
  - Serializes writes with `audit_write_lock`; computes `hash = SHA-256(prev_hash + canonical JSON without hash)`.
  - `GET /api/audit` and `POST /api/audit/verify` verify sequential integrity and report `chain_valid` and `first_broken_seq`.
- **Precedent matching** (`backend/pipeline/precedent/matcher.py`):
  - Stores `(rule_id, structure_type, road_category)` on each decision.
  - `GET /api/observations/{obs_id}/precedents` matches on `rule_id + structure_type` first (`rule_and_structure_type`), falling back to `rule_id` only (`rule_only`).
  - Populates `precedent_count` on single and listed observations.
- **Annexure export** (`GET /api/runs/{run_id}/export?format=pdf|xlsx`):
  - Delegates to `pipeline.report.build_annexure` and returns bytes with `Content-Type` and `Content-Disposition: attachment; filename="DPR_review_<run_short_id>.<fmt>"` (returns `501 NOT_IMPLEMENTED` when `pipeline.report` raises `NotImplementedError`).

## How to Run
From `backend/`:
```powershell
uvicorn app.main:app --reload
```
OpenAPI schema is served at `/openapi.json`.

Run API tests from `backend/`:
```powershell
pytest -q tests/api
```

Run linter from `backend/`:
```powershell
uvx ruff check app pipeline/run.py pipeline/precedent tests/api
```

## Environment Variables
| Variable | Default | Description |
| --- | --- | --- |
| `DPR_STORAGE` | `backend/storage` | Root storage directory containing `uploads/`, `pages/`, `exports/`, and `app.db` |
| `OLLAMA_URL` | `http://localhost:11434` | Local Ollama endpoint (reserved for downstream explanation stage) |
| `OLLAMA_MODEL` | unset | Optional Ollama model identifier |

## Known Gaps
- **Authentication / SSO stub**: Actor identity (`actor_name`, `actor_role`) is accepted directly from the `POST /api/observations/{obs_id}/decision` request body. This is a demo stub for SSO / RBAC token verification and must be replaced by verified identity middleware before production deployment.
- **Downstream pipeline stages**: `pipeline.extract`, `pipeline.checks`, `pipeline.explain`, and `pipeline.report` currently raise `NotImplementedError` in the workspace; `process_run` records stage warnings and `GET /api/runs/{run_id}/export` returns `501 NOT_IMPLEMENTED` until those agents land their implementations.
- **Reconciliation endpoint**: `GET /api/runs/{run_id}/reconciliation` currently derives comparison rows directly from persisted `Fact` rows grouped by `(kind, key)`; once `CHK` finalizes normalized reconciliation facts, cross-document comparison accuracy will improve automatically.
