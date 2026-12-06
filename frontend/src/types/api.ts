export type DocKind =
  | "dpr_report"
  | "schedule"
  | "drawing"
  | "boq"
  | "reference"
  | "other";

export type Severity = "critical" | "major" | "minor" | "advisory";

export type ObsStatus =
  | "open"
  | "accepted"
  | "rejected"
  | "overridden"
  | "closed";

export type Action = "accept" | "reject" | "override";

export type Role = "analyst" | "principal_expert" | "approver";

export type RunStatus = "created" | "processing" | "ready" | "failed";

export type DocStatus = "uploaded" | "parsing" | "ready" | "failed";

export type Category =
  | "cross_document"
  | "arithmetic"
  | "technical"
  | "completeness"
  | "code_reference";

export interface RunProgress {
  stage: string;
  percent: number;
}

export interface SeverityCounts {
  critical: number;
  major: number;
  minor: number;
  advisory: number;
}

export interface Run {
  id: string;
  name: string;
  status: RunStatus;
  progress: RunProgress;
  document_count: number;
  counts: SeverityCounts;
  coverage_percent: number | null;
  warnings: string[];
  error: string | null;
  created_at: string;
  finished_at: string | null;
}

export interface PageInfo {
  no: number;
  width_px: number;
  height_px: number;
}

export interface Document {
  id: string;
  run_id: string;
  filename: string;
  kind: DocKind;
  sha256: string;
  size_bytes: number;
  page_count: number;
  status: DocStatus;
  pages: PageInfo[];
  error: string | null;
}

export type EvidenceSource = "text" | "table" | "ocr" | "dxf" | "xlsx";

export interface Evidence {
  id: string;
  document_id: string;
  page: number;
  bbox: [number, number, number, number] | null;
  table_id: string | null;
  row: number | null;
  raw_text: string;
  source: EvidenceSource;
  attrs: Record<string, unknown>;
}

export type FactKind =
  | "chainage"
  | "structure"
  | "span"
  | "dimension"
  | "quantity"
  | "unit"
  | "boq_line"
  | "total"
  | "design_param"
  | "section"
  | "clause_ref";

export interface Fact {
  id: string;
  document_id: string;
  kind: FactKind;
  key: string;
  value: number | string | null;
  unit: string | null;
  attrs: Record<string, unknown>;
  evidence_ids: string[];
}

export interface Value {
  value: number | string | null;
  unit: string | null;
  evidence_ids: string[];
}

export interface ClauseRef {
  code: string;
  clause: string;
  edition: string;
  verified: boolean;
}

export interface Decision {
  action: Action;
  reason: string | null;
  new_severity: Severity | null;
  actor_name: string;
  actor_role: Role;
  decided_at: string;
}

export interface ObservationContext {
  structure_id?: string | null;
  structure_type?: string | null;
  road_category?: string | null;
  terrain?: string | null;
}

export type Confidence = "high" | "medium" | "low";

export interface Observation {
  id: string;
  run_id: string;
  rule_id: string;
  category: Category;
  severity: Severity;
  title: string;
  summary: string;
  expected: Value | null;
  found: Value | null;
  evidence_ids: string[];
  clause_refs: ClauseRef[];
  suggested_action: string;
  confidence: Confidence;
  context: ObservationContext;
  status: ObsStatus;
  ai_generated: boolean;
  decision: Decision | null;
  precedent_count: number;
  created_at: string;
}

export interface Rule {
  id: string;
  category: Category;
  severity: Severity;
  description: string;
  clause_ref: ClauseRef;
  inputs: string[];
  evaluator: string;
  params: Record<string, unknown>;
}

export type CoverageUnitKind =
  | "schedule_row"
  | "chainage"
  | "boq_line"
  | "drawing_label"
  | "section";

export type UncheckedReason =
  | "unreadable_scan"
  | "no_applicable_rule"
  | "parse_failed"
  | "out_of_scope";

export interface CoverageUnit {
  id: string;
  run_id: string;
  document_id: string;
  kind: CoverageUnitKind;
  ref: string;
  checked: boolean;
  rules_applied: string[];
  unchecked_reason: UncheckedReason | null;
}

export interface DocumentCoverage {
  document_id: string;
  filename: string;
  total: number;
  checked: number;
  percent: number;
}

export interface CoverageSummary {
  total: number;
  checked: number;
  percent: number;
  by_document: DocumentCoverage[];
  unchecked: CoverageUnit[];
}

export type ReconStatus = "match" | "mismatch" | "missing_in_source";

export interface ReconValue {
  document_id: string;
  value: number | string | null;
  evidence_id: string;
}

export interface ReconRow {
  key: string;
  kind: string;
  status: ReconStatus;
  values: ReconValue[];
}

export type MatchBasis = "rule_and_structure_type" | "rule_only";

export interface PrecedentItem {
  observation_id: string;
  action: Action;
  reason: string | null;
  actor_role: Role;
  decided_at: string;
  match_basis: MatchBasis;
}

export interface AuditEntry {
  seq: number;
  ts: string;
  actor_name: string;
  actor_role: Role | string;
  action: string;
  entity_type: string;
  entity_id: string;
  payload: Record<string, unknown>;
  prev_hash: string;
  hash: string;
}

export interface ChecksResult {
  observations: Observation[];
  coverage_units: CoverageUnit[];
}

export type ErrorCode =
  | "NOT_FOUND"
  | "VALIDATION"
  | "FORBIDDEN"
  | "CONFLICT"
  | "PAYLOAD_TOO_LARGE"
  | "PIPELINE_FAILED"
  | "NOT_IMPLEMENTED";

export interface ErrorDetail {
  code: ErrorCode;
  message: string;
  details: Record<string, unknown> | null;
}

export interface ErrorResponse {
  error: ErrorDetail;
}

export type ApiError = ErrorResponse;
export type { ErrorResponse as Error };
