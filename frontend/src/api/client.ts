import type {
  Category,
  DocKind,
  Document,
  Evidence,
  Fact,
  FactKind,
  Observation,
  ObsStatus,
  PrecedentItem,
  ReconRow,
  Run,
  Severity,
} from "@/types/api";
import type {
  ApiErrorDetail,
  ApiErrorEnvelope,
  AuditResponse,
  CoverageSummaryWithMatrix,
  CreateRunRequest,
  DecisionRequest,
  HealthResponse,
} from "@/types/frontend";

export class ApiClientError extends Error {
  readonly status: number;
  readonly code: ApiErrorDetail["code"] | "NETWORK_ERROR";
  readonly details: Record<string, unknown> | null;

  constructor(
    status: number,
    code: ApiErrorDetail["code"] | "NETWORK_ERROR",
    message: string,
    details: Record<string, unknown> | null = null
  ) {
    super(message);
    this.name = "ApiClientError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export function normalizeError(err: unknown): ApiErrorDetail {
  if (err instanceof ApiClientError) {
    return {
      code:
        err.code === "NETWORK_ERROR" ? "PIPELINE_FAILED" : err.code,
      message: err.message,
      details: err.details,
    };
  }
  if (err instanceof Error) {
    return {
      code: "PIPELINE_FAILED",
      message: err.message,
      details: null,
    };
  }
  return {
    code: "PIPELINE_FAILED",
    message: "An unexpected error occurred.",
    details: null,
  };
}

const API_BASE = "/api";

async function requestJson<T>(
  path: string,
  init?: RequestInit
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers: {
        ...(init?.body instanceof FormData
          ? {}
          : { "Content-Type": "application/json" }),
        ...init?.headers,
      },
    });
  } catch (networkErr) {
    throw new ApiClientError(
      0,
      "NETWORK_ERROR",
      networkErr instanceof Error
        ? networkErr.message
        : "Unable to reach API server.",
      null
    );
  }

  if (!response.ok) {
    let parsed: ApiErrorEnvelope | null = null;
    try {
      parsed = (await response.json()) as ApiErrorEnvelope;
    } catch {
      parsed = null;
    }
    if (parsed?.error) {
      throw new ApiClientError(
        response.status,
        parsed.error.code,
        parsed.error.message,
        parsed.error.details
      );
    }
    throw new ApiClientError(
      response.status,
      "PIPELINE_FAILED",
      `Request failed with HTTP ${response.status}`,
      null
    );
  }

  return (await response.json()) as T;
}

export interface ObservationFilters {
  severity?: Severity;
  status?: ObsStatus;
  category?: Category;
  document_id?: string;
}

export const api = {
  health: () => requestJson<HealthResponse>("/health"),

  listRuns: () => requestJson<Run[]>("/runs"),

  getRun: (runId: string) => requestJson<Run>(`/runs/${encodeURIComponent(runId)}`),

  createRun: (body: CreateRunRequest) =>
    requestJson<Run>("/runs", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  listDocuments: (runId: string) =>
    requestJson<Document[]>(`/runs/${encodeURIComponent(runId)}/documents`),

  getDocument: (docId: string) =>
    requestJson<Document>(`/documents/${encodeURIComponent(docId)}`),

  uploadDocuments: (runId: string, files: File[], kind?: DocKind) => {
    const formData = new FormData();
    for (const file of files) {
      formData.append("files", file);
    }
    if (kind) {
      formData.append("kind", kind);
    }
    return requestJson<Document[]>(
      `/runs/${encodeURIComponent(runId)}/documents`,
      {
        method: "POST",
        body: formData,
      }
    );
  },

  processRun: (runId: string) =>
    requestJson<Run>(`/runs/${encodeURIComponent(runId)}/process`, {
      method: "POST",
    }),

  listObservations: (runId: string, filters?: ObservationFilters) => {
    const params = new URLSearchParams();
    if (filters?.severity) params.set("severity", filters.severity);
    if (filters?.status) params.set("status", filters.status);
    if (filters?.category) params.set("category", filters.category);
    if (filters?.document_id) params.set("document_id", filters.document_id);
    const qs = params.toString();
    return requestJson<Observation[]>(
      `/runs/${encodeURIComponent(runId)}/observations${qs ? `?${qs}` : ""}`
    );
  },

  getObservation: (obsId: string) =>
    requestJson<Observation>(`/observations/${encodeURIComponent(obsId)}`),

  submitDecision: (obsId: string, body: DecisionRequest) =>
    requestJson<Observation>(
      `/observations/${encodeURIComponent(obsId)}/decision`,
      {
        method: "POST",
        body: JSON.stringify(body),
      }
    ),

  getPrecedents: (obsId: string) =>
    requestJson<PrecedentItem[]>(
      `/observations/${encodeURIComponent(obsId)}/precedents`
    ),

  listFacts: (runId: string, params?: { document_id?: string; kind?: FactKind }) => {
    const qs = new URLSearchParams();
    if (params?.document_id) qs.set("document_id", params.document_id);
    if (params?.kind) qs.set("kind", params.kind);
    const q = qs.toString();
    return requestJson<Fact[]>(
      `/runs/${encodeURIComponent(runId)}/facts${q ? `?${q}` : ""}`
    );
  },

  getEvidence: (evidenceId: string) =>
    requestJson<Evidence>(`/evidence/${encodeURIComponent(evidenceId)}`),

  getPageImageUrl: (docId: string, pageNo: number) =>
    `${API_BASE}/documents/${encodeURIComponent(docId)}/pages/${pageNo}.png`,

  getReconciliation: (runId: string) =>
    requestJson<ReconRow[]>(
      `/runs/${encodeURIComponent(runId)}/reconciliation`
    ),

  getCoverage: (runId: string) =>
    requestJson<CoverageSummaryWithMatrix>(
      `/runs/${encodeURIComponent(runId)}/coverage`
    ),

  getAudit: () => requestJson<AuditResponse>("/audit"),

  verifyAudit: () =>
    requestJson<AuditResponse>("/audit/verify", {
      method: "POST",
    }),

  exportAnnexure: async (runId: string, format: "pdf" | "xlsx") => {
    let response: Response;
    try {
      response = await fetch(
        `${API_BASE}/runs/${encodeURIComponent(runId)}/export?format=${format}`
      );
    } catch (networkErr) {
      throw new ApiClientError(
        0,
        "NETWORK_ERROR",
        networkErr instanceof Error
          ? networkErr.message
          : "Unable to download annexure.",
        null
      );
    }

    if (!response.ok) {
      let parsed: ApiErrorEnvelope | null = null;
      try {
        parsed = (await response.json()) as ApiErrorEnvelope;
      } catch {
        parsed = null;
      }
      if (parsed?.error) {
        throw new ApiClientError(
          response.status,
          parsed.error.code,
          parsed.error.message,
          parsed.error.details
        );
      }
      throw new ApiClientError(
        response.status,
        "PIPELINE_FAILED",
        `Export failed with HTTP ${response.status}`,
        null
      );
    }

    const blob = await response.blob();
    const disposition = response.headers.get("Content-Disposition") ?? "";
    const match = /filename="?([^";\n]+)"?/i.exec(disposition);
    const filename = match?.[1] ?? `${runId}_annexure.${format}`;
    return { blob, filename };
  },
};
