import type {
  Action,
  AuditEntry,
  CoverageSummary,
  CoverageUnitKind,
  ErrorDetail,
  ErrorResponse,
  Role,
  Severity,
} from "@/types/api";

export type NormalizedBbox = [number, number, number, number];

export type ApiErrorDetail = ErrorDetail;
export type ApiErrorEnvelope = ErrorResponse;

export interface AuditResponse {
  entries: AuditEntry[];
  chain_valid: boolean;
  first_broken_seq: number | null;
}

export interface CreateRunRequest {
  name: string;
}

export interface DecisionRequest {
  action: Action;
  reason: string | null;
  new_severity: Severity | null;
  actor_name: string;
  actor_role: Role;
}

export interface HealthResponse {
  status: string;
  version: string;
}

export interface CoverageHeatmapCell {
  rule_id: string;
  rule_description?: string;
  unit_kind: CoverageUnitKind;
  checked_count: number;
}

export interface CoverageSummaryWithMatrix extends CoverageSummary {
  rule_unit_matrix?: CoverageHeatmapCell[];
}
