import { http, HttpResponse } from "msw";
import { detectDocKindFromFilename } from "@/lib/validation";
import {
  initialMockAuditState,
  initialMockDocuments,
  initialMockEvidence,
  initialMockFacts,
  initialMockObservations,
  initialMockRuns,
  MOCK_RUN_PRIMARY_ID,
  mockCoverageSummary,
  mockPrecedentsByObs,
  mockReconciliationRows,
} from "@/mocks/data";
import { renderMockPagePng } from "@/mocks/pageRenderer";
import type {
  Category,
  DocKind,
  Document,
  Evidence,
  Fact,
  Observation,
  ObsStatus,
  ReconRow,
  Role,
  Run,
  Severity,
} from "@/types/api";
import type {
  ApiErrorEnvelope,
  AuditResponse,
  CoverageSummaryWithMatrix,
  CreateRunRequest,
  DecisionRequest,
} from "@/types/frontend";

// Stateful in-memory mock store for interactive browser & test sessions
interface MockStore {
  runs: Run[];
  documentsByRun: Record<string, Document[]>;
  observations: Observation[];
  evidenceById: Record<string, Evidence>;
  facts: Fact[];
  reconciliationByRun: Record<string, ReconRow[]>;
  coverageByRun: Record<string, CoverageSummaryWithMatrix>;
  audit: AuditResponse;
  processingStepByRun: Record<string, number>;
}

const PROCESSING_STAGES = [
  { stage: "ingest", percent: 15 },
  { stage: "render", percent: 35 },
  { stage: "extract", percent: 55 },
  { stage: "check", percent: 75 },
  { stage: "explain", percent: 90 },
  { stage: "persist", percent: 100 },
];

function createInitialStore(): MockStore {
  return {
    runs: structuredClone(initialMockRuns),
    documentsByRun: structuredClone(initialMockDocuments),
    observations: structuredClone(initialMockObservations),
    evidenceById: structuredClone(initialMockEvidence),
    facts: structuredClone(initialMockFacts),
    reconciliationByRun: {
      [MOCK_RUN_PRIMARY_ID]: structuredClone(mockReconciliationRows),
    },
    coverageByRun: {
      [MOCK_RUN_PRIMARY_ID]: structuredClone(mockCoverageSummary),
    },
    audit: structuredClone(initialMockAuditState),
    processingStepByRun: {},
  };
}

let store: MockStore = createInitialStore();

export function resetMockStore() {
  store = createInitialStore();
}

function errorResponse(
  status: number,
  code: ApiErrorEnvelope["error"]["code"],
  message: string,
  details: Record<string, unknown> | null = null
) {
  const body: ApiErrorEnvelope = {
    error: { code, message, details },
  };
  return HttpResponse.json(body, { status });
}

function randomHex8(): string {
  return Math.floor(Math.random() * 0xffffffff)
    .toString(16)
    .padStart(8, "0");
}

function pseudoHash(seed: string): string {
  let h = 2166136261;
  for (let i = 0; i < seed.length; i++) {
    h ^= seed.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  const block = (h >>> 0).toString(16).padStart(8, "0");
  return block.repeat(8);
}

function appendAuditEntry(
  actorName: string,
  actorRole: Role,
  action: string,
  entityType: string,
  entityId: string,
  payload: Record<string, unknown>
) {
  const prev = store.audit.entries[store.audit.entries.length - 1];
  const seq = (prev?.seq ?? 0) + 1;
  const prevHash =
    prev?.hash ??
    "0000000000000000000000000000000000000000000000000000000000000000";
  const ts = new Date().toISOString();
  const hash = pseudoHash(`${seq}:${prevHash}:${action}:${entityId}:${ts}`);
  store.audit.entries.push({
    seq,
    ts,
    actor_name: actorName,
    actor_role: actorRole,
    action,
    entity_type: entityType,
    entity_id: entityId,
    payload,
    prev_hash: prevHash,
    hash,
  });
}

function computeSeverityCounts(obsList: Observation[]) {
  const counts = { critical: 0, major: 0, minor: 0, advisory: 0 };
  for (const o of obsList) {
    counts[o.severity] += 1;
  }
  return counts;
}

export const handlers = [
  http.get("/api/health", () => {
    return HttpResponse.json({ status: "ok", version: "0.1.0-mock" });
  }),

  http.get("/api/runs", () => {
    return HttpResponse.json(store.runs);
  }),

  http.post("/api/runs", async ({ request }) => {
    const body = (await request.json().catch(() => null)) as CreateRunRequest | null;
    const name = body?.name?.trim();
    if (!name) {
      return errorResponse(422, "VALIDATION", "Run name is required.");
    }
    const newRun: Run = {
      id: `RUN-${randomHex8()}`,
      name,
      status: "created",
      progress: { stage: "ingest", percent: 0 },
      document_count: 0,
      counts: { critical: 0, major: 0, minor: 0, advisory: 0 },
      coverage_percent: null,
      warnings: [],
      error: null,
      created_at: new Date().toISOString(),
      finished_at: null,
    };
    store.runs.unshift(newRun);
    store.documentsByRun[newRun.id] = [];
    appendAuditEntry(
      "Officer",
      "analyst",
      "RUN_CREATED",
      "run",
      newRun.id,
      { name: newRun.name }
    );
    return HttpResponse.json(newRun, { status: 201 });
  }),

  http.get("/api/runs/:runId", ({ params }) => {
    const runId = String(params.runId);
    const run = store.runs.find((r) => r.id === runId);
    if (!run) {
      return errorResponse(404, "NOT_FOUND", `Run ${runId} not found.`);
    }

    // Advance mock processing stages smoothly on polling
    if (run.status === "processing") {
      const step = store.processingStepByRun[runId] ?? 0;
      const stageObj = PROCESSING_STAGES[step];
      if (stageObj) {
        run.progress = { ...stageObj };
        if (step >= PROCESSING_STAGES.length - 1) {
          run.status = "ready";
          run.finished_at = new Date().toISOString();
          const docs = store.documentsByRun[runId] ?? [];
          for (const d of docs) {
            d.status = "ready";
          }
          // Generate synthetic mock observation if none exist for a newly uploaded run
          const existingObs = store.observations.filter((o) => o.run_id === runId);
          if (existingObs.length === 0 && docs.length > 0 && docs[0]) {
            const firstDoc = docs[0];
            const evId = `EV-${firstDoc.id}-00001`;
            store.evidenceById[evId] = {
              id: evId,
              document_id: firstDoc.id,
              page: 1,
              bbox: [0.1, 0.25, 0.9, 0.34],
              table_id: null,
              row: null,
              raw_text: `Mock extracted section from ${firstDoc.filename} requiring officer check.`,
              source: "text",
              attrs: {},
            };
            const obs: Observation = {
              id: `OBS-${runId}-0001`,
              run_id: runId,
              rule_id: "CHK-COMP-001",
              category: "completeness",
              severity: "major",
              title: `Mock cross-check observation for ${firstDoc.filename}`,
              summary:
                "Mock finding generated after processing newly uploaded DPR files.",
              expected: { value: "Schedule-B alignment", unit: null, evidence_ids: [] },
              found: { value: "Pending verification", unit: null, evidence_ids: [evId] },
              evidence_ids: [evId],
              clause_refs: [
                { code: "IRC:SP:84", clause: "Cl. 2.1", edition: "2019", verified: false },
              ],
              suggested_action: "Review uploaded document page 1 evidence.",
              confidence: "medium",
              context: { structure_type: "general" },
              status: "open",
              ai_generated: true,
              decision: null,
              precedent_count: 0,
              created_at: new Date().toISOString(),
            };
            store.observations.push(obs);
            run.counts = computeSeverityCounts([obs]);
            run.coverage_percent = 82.5;
            store.coverageByRun[runId] = {
              total: 40,
              checked: 33,
              percent: 82.5,
              by_document: docs.map((d) => ({
                document_id: d.id,
                filename: d.filename,
                total: Math.ceil(40 / docs.length),
                checked: Math.ceil(33 / docs.length),
                percent: 82.5,
              })),
              unchecked: [
                {
                  id: `CU-${firstDoc.id}-00001`,
                  run_id: runId,
                  document_id: firstDoc.id,
                  kind: "section",
                  ref: `${firstDoc.filename} Appendix — Mock Unchecked Item`,
                  checked: false,
                  rules_applied: [],
                  unchecked_reason: "no_applicable_rule",
                },
              ],
              rule_unit_matrix: [
                {
                  rule_id: "CHK-COMP-001",
                  rule_description: "Document completeness check",
                  unit_kind: "section",
                  checked_count: 14,
                },
              ],
            };
            store.reconciliationByRun[runId] = [
              {
                key: "Uploaded Pack Summary",
                kind: "section",
                status: "match",
                values: docs.map((d) => ({
                  document_id: d.id,
                  value: "Present",
                  evidence_id: d.id === firstDoc.id ? evId : "",
                })),
              },
            ];
          }
          appendAuditEntry(
            "Pipeline Worker",
            "analyst",
            "PIPELINE_COMPLETED",
            "run",
            runId,
            { coverage_percent: run.coverage_percent }
          );
        } else {
          store.processingStepByRun[runId] = step + 1;
        }
      }
    }

    return HttpResponse.json(run);
  }),

  http.get("/api/runs/:runId/documents", ({ params }) => {
    const runId = String(params.runId);
    const run = store.runs.find((r) => r.id === runId);
    if (!run) {
      return errorResponse(404, "NOT_FOUND", `Run ${runId} not found.`);
    }
    return HttpResponse.json(store.documentsByRun[runId] ?? []);
  }),

  http.post("/api/runs/:runId/documents", async ({ params, request }) => {
    const runId = String(params.runId);
    const run = store.runs.find((r) => r.id === runId);
    if (!run) {
      return errorResponse(404, "NOT_FOUND", `Run ${runId} not found.`);
    }

    const formData = await request.formData();
    const explicitKind = formData.get("kind") as DocKind | null;
    const files = formData
      .getAll("files")
      .filter((item): item is File => item instanceof File);

    if (files.length === 0) {
      return errorResponse(422, "VALIDATION", "At least one file is required.");
    }

    const createdDocs: Document[] = files.map((file) => {
      const docId = `DOC-${randomHex8()}`;
      const kind = explicitKind || detectDocKindFromFilename(file.name);
      return {
        id: docId,
        run_id: runId,
        filename: file.name,
        kind,
        sha256: pseudoHash(`${docId}:${file.name}:${file.size}`),
        size_bytes: file.size || 128_000,
        page_count: 2,
        status: "uploaded",
        pages: [
          { no: 1, width_px: 1240, height_px: 1754 },
          { no: 2, width_px: 1240, height_px: 1754 },
        ],
        error: null,
      };
    });

    const list = store.documentsByRun[runId] ?? [];
    list.push(...createdDocs);
    store.documentsByRun[runId] = list;
    run.document_count = list.length;

    appendAuditEntry(
      "Officer",
      "analyst",
      "DOCUMENTS_UPLOADED",
      "run",
      runId,
      { filenames: createdDocs.map((d) => d.filename) }
    );

    return HttpResponse.json(createdDocs, { status: 201 });
  }),

  http.post("/api/runs/:runId/process", ({ params }) => {
    const runId = String(params.runId);
    const run = store.runs.find((r) => r.id === runId);
    if (!run) {
      return errorResponse(404, "NOT_FOUND", `Run ${runId} not found.`);
    }
    const docs = store.documentsByRun[runId] ?? [];
    if (docs.length === 0) {
      return errorResponse(
        422,
        "VALIDATION",
        "Upload at least one DPR document before starting processing."
      );
    }

    run.status = "processing";
    run.progress = { stage: "ingest", percent: 15 };
    store.processingStepByRun[runId] = 1;
    for (const d of docs) {
      d.status = "parsing";
    }

    appendAuditEntry(
      "Officer",
      "analyst",
      "PIPELINE_STARTED",
      "run",
      runId,
      { document_count: docs.length }
    );

    return HttpResponse.json(run, { status: 202 });
  }),

  http.get("/api/runs/:runId/observations", ({ params, request }) => {
    const runId = String(params.runId);
    const run = store.runs.find((r) => r.id === runId);
    if (!run) {
      return errorResponse(404, "NOT_FOUND", `Run ${runId} not found.`);
    }
    const url = new URL(request.url);
    const severity = url.searchParams.get("severity") as Severity | null;
    const status = url.searchParams.get("status") as ObsStatus | null;
    const category = url.searchParams.get("category") as Category | null;
    const documentId = url.searchParams.get("document_id");

    const filtered = store.observations.filter((obs) => {
      if (obs.run_id !== runId) return false;
      if (severity && obs.severity !== severity) return false;
      if (status && obs.status !== status) return false;
      if (category && obs.category !== category) return false;
      if (documentId) {
        const matchesDoc = obs.evidence_ids.some(
          (evId) => store.evidenceById[evId]?.document_id === documentId
        );
        if (!matchesDoc) return false;
      }
      return true;
    });

    return HttpResponse.json(filtered);
  }),

  http.get("/api/observations/:obsId", ({ params }) => {
    const obsId = String(params.obsId);
    const obs = store.observations.find((o) => o.id === obsId);
    if (!obs) {
      return errorResponse(404, "NOT_FOUND", `Observation ${obsId} not found.`);
    }
    return HttpResponse.json(obs);
  }),

  http.post("/api/observations/:obsId/decision", async ({ params, request }) => {
    const obsId = String(params.obsId);
    const obs = store.observations.find((o) => o.id === obsId);
    if (!obs) {
      return errorResponse(404, "NOT_FOUND", `Observation ${obsId} not found.`);
    }

    if (obs.decision !== null) {
      return errorResponse(
        409,
        "CONFLICT",
        `Observation ${obsId} already has a recorded decision.`
      );
    }

    const body = (await request.json().catch(() => null)) as DecisionRequest | null;
    if (!body) {
      return errorResponse(422, "VALIDATION", "Invalid decision payload.");
    }

    if (obs.severity === "critical" && body.actor_role !== "approver") {
      return errorResponse(
        403,
        "FORBIDDEN",
        "Critical observations can only be decided by an Approver."
      );
    }

    const trimmedReason = (body.reason ?? "").trim();
    if (
      (body.action === "reject" || body.action === "override") &&
      trimmedReason.length < 10
    ) {
      return errorResponse(
        422,
        "VALIDATION",
        `Action '${body.action}' requires a reason of at least 10 characters.`
      );
    }

    if (body.action === "override" && !body.new_severity) {
      return errorResponse(
        422,
        "VALIDATION",
        "Action 'override' requires new_severity."
      );
    }

    const nextStatus: ObsStatus =
      body.action === "accept"
        ? "accepted"
        : body.action === "reject"
          ? "rejected"
          : "overridden";

    obs.status = nextStatus;
    if (body.action === "override" && body.new_severity) {
      obs.severity = body.new_severity;
    }
    obs.decision = {
      action: body.action,
      reason: trimmedReason || null,
      new_severity: body.action === "override" ? body.new_severity : null,
      actor_name: body.actor_name,
      actor_role: body.actor_role,
      decided_at: new Date().toISOString(),
    };

    const run = store.runs.find((r) => r.id === obs.run_id);
    if (run) {
      run.counts = computeSeverityCounts(
        store.observations.filter((o) => o.run_id === run.id)
      );
    }

    appendAuditEntry(
      body.actor_name,
      body.actor_role,
      "OBSERVATION_DECIDED",
      "observation",
      obs.id,
      {
        action: body.action,
        new_severity: body.new_severity,
        reason: trimmedReason || null,
      }
    );

    return HttpResponse.json(obs);
  }),

  http.get("/api/observations/:obsId/precedents", ({ params }) => {
    const obsId = String(params.obsId);
    const obs = store.observations.find((o) => o.id === obsId);
    if (!obs) {
      return errorResponse(404, "NOT_FOUND", `Observation ${obsId} not found.`);
    }
    return HttpResponse.json(mockPrecedentsByObs[obsId] ?? []);
  }),

  http.get("/api/runs/:runId/facts", ({ params }) => {
    const runId = String(params.runId);
    const docs = store.documentsByRun[runId] ?? [];
    const docIds = new Set(docs.map((d) => d.id));
    return HttpResponse.json(
      store.facts.filter((f) => docIds.has(f.document_id))
    );
  }),

  http.get("/api/evidence/:evidenceId", ({ params }) => {
    const evId = String(params.evidenceId);
    const ev = store.evidenceById[evId];
    if (!ev) {
      return errorResponse(404, "NOT_FOUND", `Evidence ${evId} not found.`);
    }
    return HttpResponse.json(ev);
  }),

  http.get("/api/documents/:docId", ({ params }) => {
    const docId = String(params.docId);
    for (const docs of Object.values(store.documentsByRun)) {
      const found = docs.find((d) => d.id === docId);
      if (found) return HttpResponse.json(found);
    }
    return errorResponse(404, "NOT_FOUND", `Document ${docId} not found.`);
  }),

  http.get("/api/documents/:docId/pages/:pageFile", async ({ params }) => {
    const docId = String(params.docId);
    const pageFile = String(params.pageFile);
    const pageNo = Number.parseInt(pageFile.replace(/\.png$/i, ""), 10) || 1;

    let doc: Document | undefined;
    for (const docs of Object.values(store.documentsByRun)) {
      const found = docs.find((d) => d.id === docId);
      if (found) {
        doc = found;
        break;
      }
    }

    const evidencesOnPage = Object.values(store.evidenceById).filter(
      (ev) => ev.document_id === docId && ev.page === pageNo
    );

    const pngBuffer = await renderMockPagePng(doc, pageNo, evidencesOnPage);
    return new HttpResponse(pngBuffer, {
      status: 200,
      headers: {
        "Content-Type": "image/png",
        "Cache-Control": "no-store",
      },
    });
  }),

  http.get("/api/runs/:runId/reconciliation", ({ params }) => {
    const runId = String(params.runId);
    const run = store.runs.find((r) => r.id === runId);
    if (!run) {
      return errorResponse(404, "NOT_FOUND", `Run ${runId} not found.`);
    }
    return HttpResponse.json(store.reconciliationByRun[runId] ?? []);
  }),

  http.get("/api/runs/:runId/coverage", ({ params }) => {
    const runId = String(params.runId);
    const run = store.runs.find((r) => r.id === runId);
    if (!run) {
      return errorResponse(404, "NOT_FOUND", `Run ${runId} not found.`);
    }
    const cov = store.coverageByRun[runId];
    if (!cov) {
      return HttpResponse.json({
        total: 0,
        checked: 0,
        percent: 0,
        by_document: [],
        unchecked: [],
        rule_unit_matrix: [],
      } satisfies CoverageSummaryWithMatrix);
    }
    return HttpResponse.json(cov);
  }),

  http.get("/api/audit", () => {
    return HttpResponse.json(store.audit);
  }),

  http.post("/api/audit/verify", () => {
    // Re-check prev_hash linkage across mock entries
    let chainValid = true;
    let firstBrokenSeq: number | null = null;
    for (let i = 1; i < store.audit.entries.length; i++) {
      const prev = store.audit.entries[i - 1];
      const curr = store.audit.entries[i];
      if (prev && curr && curr.prev_hash !== prev.hash) {
        chainValid = false;
        firstBrokenSeq = curr.seq;
        break;
      }
    }
    store.audit.chain_valid = chainValid;
    store.audit.first_broken_seq = firstBrokenSeq;
    return HttpResponse.json(store.audit);
  }),

  http.get("/api/runs/:runId/export", ({ params, request }) => {
    const runId = String(params.runId);
    const run = store.runs.find((r) => r.id === runId);
    if (!run) {
      return errorResponse(404, "NOT_FOUND", `Run ${runId} not found.`);
    }
    const url = new URL(request.url);
    const format = url.searchParams.get("format") === "xlsx" ? "xlsx" : "pdf";
    const obsList = store.observations.filter((o) => o.run_id === runId);

    if (format === "pdf") {
      const textContent = `%PDF-1.4
1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj
2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj
3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj
4 0 obj << /Length 168 >> stream
BT /F1 12 Tf 40 740 Td (NHAI DPR Review Assistant - Mock Annexure PDF) Tj 0 -20 Td (Run: ${run.id} | Observations: ${obsList.length}) Tj ET
endstream endobj
5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj
xref
0 6
0000000000 65535 f 
0000000009 00000 n 
0000000058 00000 n 
0000000115 00000 n 
0000000241 00000 n 
0000000460 00000 n 
trailer << /Size 6 /Root 1 0 R >>
startxref
530
%%EOF`;
      return new HttpResponse(textContent, {
        status: 200,
        headers: {
          "Content-Type": "application/pdf",
          "Content-Disposition": `attachment; filename="${run.id}_mock_annexure.pdf"`,
        },
      });
    }

    const csvFallback = [
      ["Observation ID", "Rule ID", "Severity", "Status", "Title", "Suggested Action"].join(","),
      ...obsList.map((o) =>
        [
          o.id,
          o.rule_id,
          o.severity,
          o.status,
          `"${o.title.replace(/"/g, '""')}"`,
          `"${o.suggested_action.replace(/"/g, '""')}"`,
        ].join(",")
      ),
    ].join("\n");

    return new HttpResponse(csvFallback, {
      status: 200,
      headers: {
        "Content-Type":
          "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "Content-Disposition": `attachment; filename="${run.id}_mock_annexure.xlsx"`,
      },
    });
  }),
];
