# CONTRACT.md: DPR Review Assistant (NHAI Hackathon 8.0)

## 0. Scope lock (24 hours)
MUST
1. Create a run and upload the DPR pack (PDF, XLSX, DXF; DWG only if a converter is available).
2. Extract facts with evidence: page, bounding box, table row.
3. Reconcile technical schedules against DPR text, drawings and BOQ: structure IDs, counts, chainages, spans and dimensions, BOQ arithmetic and totals.
4. At least 5 technical rules whose clause references come from the reference documents in the sample pack.
5. Observations with evidence links, severity, suggested action, ai_generated = true.
6. Officer workbench: observation list, evidence viewer with highlight, accept / reject / override with reason, approver-only control on critical items.
7. Tamper-evident audit ledger with a verify action.
8. Coverage certificate: units checked, total, unchecked with reasons.
9. Annexure export in PDF and XLSX.
SHOULD: precedent memory (decisions matched on rule_id and structure_type).
COULD (cut first): revision diff and closure tracker; benchmark outlier radar.

## 1. Repository layout and ownership
dpr-review/
  CONTRACT.md                        LEAD
  README.md                          DOC
  .gitignore                         LEAD
  data/sample/                       (gitignored) organisers' sample pack
  backend/
    app/main.py, api/, core/, models/   API
    app/schemas.py                      LEAD creates, API owns afterwards
    pipeline/run.py                     API
    pipeline/precedent/                 API
    pipeline/ingest/, extract/, normalize/, render/   EXT
    pipeline/checks/, rules/definitions/, graph/, coverage/   CHK
    pipeline/explain/, report/          REP
    storage/                            (gitignored) runtime files
    tests/<module>/                     each agent tests its own module
  frontend/                             FE
  eval/                                 QA
  scripts/dev.sh, scripts/smoke.sh      QA
  docs/methodology.md                   DOC
  docs/status/<AGENT>.md                written by each agent when done
  docs/requests/<AGENT>.md              cross-agent requests
  submission/                           DOC

OWNERSHIP RULE: edit only the paths you own. Need a change elsewhere? Write it in docs/requests/<YOUR_AGENT>.md and code against a stub meanwhile.

## 2. Stack
Backend: Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2.0 on SQLite, PyMuPDF (AGPL, flag for procurement), pdfplumber, pytesseract (or PaddleOCR), openpyxl, ezdxf, rapidfuzz, networkx, reportlab, pypdf, pytest, ruff.
Optional LLM: Ollama at OLLAMA_URL (default http://localhost:11434), model from OLLAMA_MODEL. If unreachable, template mode is used.
Frontend: Vite, React 18, TypeScript strict, Tailwind CSS, shadcn/ui, TanStack Query, React Router, react-resizable-panels, lucide-react, MSW for mocks, Vitest, Testing Library, openapi-typescript. Font: IBM Plex Sans.
Env vars: VITE_USE_MOCKS (true|false), OLLAMA_URL, OLLAMA_MODEL, DPR_STORAGE (default backend/storage).

## 3. Types
ID FORMATS
- RUN and DOC: prefix + 8 random hex, e.g. DOC-1a2b3c4d.
- EV, FT, CU: <PREFIX>-<parent_id>-<5-digit counter>, deterministic, e.g. EV-DOC-1a2b3c4d-00012. Parent is the document id.
- OBS: OBS-<run_id>-<4-digit counter>.
- AUD: AUD-<seq>.

ENUMS (exact strings)
DocKind: dpr_report | schedule | drawing | boq | reference | other
Severity: critical | major | minor | advisory
ObsStatus: open | accepted | rejected | overridden | closed
Action: accept | reject | override
Role: analyst | principal_expert | approver
RunStatus: created | processing | ready | failed
DocStatus: uploaded | parsing | ready | failed
Category: cross_document | arithmetic | technical | completeness | code_reference

SEVERITY MEANING (rules set severity, not runtime heuristics)
- critical: would change an approval decision. Example: a structure in the schedule is absent from drawings or text; a mandatory design parameter falls outside its clause.
- major: will cause quantity or cost variation at execution. Example: BOQ arithmetic or total errors, duplicate items with different quantities, span or count contradictions.
- minor: consistency issue that does not change scope. Example: chainage difference within tolerance, unit notation, rounding.
- advisory: note for the officer. Example: superseded code edition, optional section missing, unverified clause.

MODELS (JSON field names are exact)
Run: id, name, status, progress {stage, percent}, document_count, counts {critical, major, minor, advisory}, coverage_percent (number|null), warnings [string], error (string|null), created_at, finished_at (string|null)
Document: id, run_id, filename, kind, sha256, size_bytes, page_count, status, pages [{no, width_px, height_px}], error (string|null)
Evidence: id, document_id, page (1-based), bbox [x0,y0,x1,y1] normalised 0..1, origin top-left, or null; table_id (string|null), row (int|null, 0-based), raw_text, source (text|table|ocr|dxf|xlsx), attrs {}
Fact: id, document_id, kind (chainage|structure|span|dimension|quantity|unit|boq_line|total|design_param|section|clause_ref), key, value (number|string|null), unit (string|null), attrs {}, evidence_ids [string]
Value: value, unit (string|null), evidence_ids [string]
ClauseRef: code (e.g. "IRC:73"), clause, edition, verified (bool)
Decision: action, reason (string|null), new_severity (Severity|null), actor_name, actor_role, decided_at
Observation: id, run_id, rule_id, category, severity, title, summary, expected (Value|null), found (Value|null), evidence_ids [string], clause_refs [ClauseRef], suggested_action, confidence (high|medium|low), context {structure_id?, structure_type?, road_category?, terrain?}, status, ai_generated (always true), decision (Decision|null), precedent_count (int), created_at
Rule: id, category, severity, description, clause_ref (ClauseRef), inputs [string], evaluator (string), params {}
CoverageUnit: id, run_id, document_id, kind (schedule_row|chainage|boq_line|drawing_label|section), ref, checked (bool), rules_applied [string], unchecked_reason (unreadable_scan|no_applicable_rule|parse_failed|out_of_scope|null)
CoverageSummary: total, checked, percent, by_document [{document_id, filename, total, checked, percent}], unchecked [CoverageUnit]
ReconRow: key, kind, status (match|mismatch|missing_in_source), values [{document_id, value, evidence_id}]
PrecedentItem: observation_id, action, reason (string|null), actor_role, decided_at, match_basis (rule_and_structure_type|rule_only)
AuditEntry: seq, ts, actor_name, actor_role, action, entity_type, entity_id, payload {}, prev_hash, hash
PageInfo: no, width_px, height_px
ChecksResult: observations [Observation], coverage_units [CoverageUnit]
Error: {"error": {"code": NOT_FOUND|VALIDATION|FORBIDDEN|CONFLICT|PAYLOAD_TOO_LARGE|PIPELINE_FAILED|NOT_IMPLEMENTED, "message": string, "details": object|null}}

## 4. Endpoints (JSON unless noted; all under /api)
POST /runs                               body {name} -> Run (201)
GET  /runs -> Run[]
GET  /runs/{run_id} -> Run
POST /runs/{run_id}/documents            multipart: files[], optional kind -> Document[] (201)
GET  /runs/{run_id}/documents -> Document[]
POST /runs/{run_id}/process -> Run (202)
GET  /runs/{run_id}/observations?severity&status&category&document_id -> Observation[]
GET  /runs/{run_id}/facts?document_id&kind -> Fact[] (max 5000)
GET  /runs/{run_id}/reconciliation -> ReconRow[]
GET  /runs/{run_id}/coverage -> CoverageSummary
GET  /runs/{run_id}/export?format=pdf|xlsx -> file bytes
GET  /documents/{doc_id} -> Document
GET  /documents/{doc_id}/pages/{page_no}.png -> image/png
GET  /evidence/{evidence_id} -> Evidence
GET  /observations/{obs_id} -> Observation
POST /observations/{obs_id}/decision     body {action, reason, new_severity, actor_name, actor_role} -> Observation
GET  /observations/{obs_id}/precedents -> PrecedentItem[]
GET  /audit -> {entries: AuditEntry[], chain_valid: bool, first_broken_seq: int|null}
POST /audit/verify -> same shape as GET /audit
GET  /health -> {status: "ok", version}

Decision rules:
- reject and override need a reason of at least 10 characters.
- override needs new_severity.
- Any change to a critical observation requires actor_role = approver, else 403 FORBIDDEN.
- A second decision on the same observation is 409 CONFLICT.
- Status after decision: accept -> accepted, reject -> rejected, override -> overridden.

## 5. Pipeline functions (Pydantic types from app/schemas.py)
pipeline/ingest:    classify(path: Path) -> DocKind
pipeline/render:    render_pages(path: Path, document_id: str, out_dir: Path, dpi: int = 150) -> list[PageInfo]
pipeline/extract:   extract_document(path: Path, document_id: str, kind: DocKind) -> tuple[list[Fact], list[Evidence]]
pipeline/normalize: parse_chainage(s: str) -> int | None        # "KM 12+450" -> 12450
                    parse_indian_number(s: str) -> float | None # "2,00,000" -> 200000.0; "1.5 Cr" -> 15000000.0
                    normalize_unit(s: str) -> str | None        # "cu.m" -> "cum"; "sq.m" -> "sqm"
pipeline/rules:     load_rules(rules_dir: Path) -> list[Rule]
pipeline/checks:    run_all(facts: list[Fact], evidence_by_id: dict[str, Evidence], rules_dir: Path, run_id: str) -> ChecksResult
pipeline/explain:   enrich(obs: Observation, facts_by_id: dict[str, Fact], evidence_by_id: dict[str, Evidence]) -> Observation
pipeline/report:    build_annexure(run: Run, observations: list[Observation], coverage: CoverageSummary, evidence_by_id: dict[str, Evidence], fmt: str) -> bytes
pipeline/run:       process_run(run_id: str) -> None
  Stages in order: ingest, render, extract, check, explain, persist. Update Run.progress at each stage. A failing document is marked failed and the run continues. Never leave a run stuck in "processing".

## 6. Non-negotiables (all agents)
1. Local only. No third-party AI or cloud calls on document content.
2. Never commit data/ or any sample content. The sample is restricted to this hackathon.
3. Never invent clause numbers, table values, thresholds or edition years. Take them from the reference documents in data/sample. If you can't find one, set verified = false and say so in the summary.
4. Every Observation cites evidence. Absence findings cite where the item was expected, such as the schedule page or the DPR table of contents.
5. Generated text may not introduce any number, chainage or ID that is absent from its structured input.
6. Severity is set by rules, never at runtime.
7. Edit only your owned paths. Cross-agent requests go in docs/requests/.
8. Commit often on your branch agent/<name>. Never push to main. LEAD merges.
9. When done, write docs/status/<AGENT>.md: what works, how to run it, known gaps.

## 7. Demo definition of done
1. scripts/dev.sh starts the backend on 8000 and the frontend on 5173.
2. Upload the sample pack, process it, and observations appear with evidence.
3. Selecting an observation shows its page with the highlight in the right place.
4. Accept, reject and override work. Overriding a critical item as a non-approver returns 403, and the UI explains why.
5. The audit ledger shows entries and Verify passes. Editing one row in app.db makes Verify fail.
6. The coverage certificate shows totals and the unchecked list.
7. PDF and XLSX annexures download and open.
8. eval/report.md shows recall, precision and misses on the seeded set.

## 8. Change log (LEAD appends dated entries)