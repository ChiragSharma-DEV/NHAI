import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";
import type {
  Category,
  DocKind,
  ObsStatus,
  Role,
  RunStatus,
  Severity,
  UncheckedReason,
} from "@/types/api";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export const USE_MOCKS = import.meta.env.VITE_USE_MOCKS === "true";

export const ROLE_LABELS: Record<Role, string> = {
  analyst: "Analyst",
  principal_expert: "Principal Expert",
  approver: "Approver",
};

export const ROLE_DEFAULT_ACTORS: Record<Role, string> = {
  analyst: "S. Kulkarni (Analyst)",
  principal_expert: "Dr. R. Deshmukh (Principal Expert)",
  approver: "V. Rao, CGM (Approver)",
};

export const SEVERITY_ORDER: Severity[] = [
  "critical",
  "major",
  "minor",
  "advisory",
];

export const SEVERITY_LABELS: Record<Severity, string> = {
  critical: "Critical",
  major: "Major",
  minor: "Minor",
  advisory: "Advisory",
};

export const STATUS_LABELS: Record<ObsStatus, string> = {
  open: "Open",
  accepted: "Accepted",
  rejected: "Rejected",
  overridden: "Overridden",
  closed: "Closed",
};

export const CATEGORY_LABELS: Record<Category, string> = {
  cross_document: "Cross-Doc",
  arithmetic: "Arithmetic",
  technical: "Technical",
  completeness: "Completeness",
  code_reference: "Code Ref",
};

export const DOC_KIND_LABELS: Record<DocKind, string> = {
  dpr_report: "DPR Report",
  schedule: "Schedule",
  drawing: "Drawing",
  boq: "BOQ",
  reference: "Reference Code",
  other: "Other",
};

export const RUN_STATUS_LABELS: Record<RunStatus, string> = {
  created: "Created",
  processing: "Processing",
  ready: "Ready",
  failed: "Failed",
};

export const UNCHECKED_REASON_LABELS: Record<UncheckedReason, string> = {
  unreadable_scan: "Unreadable Scan",
  no_applicable_rule: "No Applicable Rule",
  parse_failed: "Parse Failed",
  out_of_scope: "Out of Scope",
};

export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  const kb = bytes / 1024;
  if (kb < 1024) return `${kb.toFixed(1)} KB`;
  const mb = kb / 1024;
  return `${mb.toFixed(2)} MB`;
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("en-IN", {
    year: "numeric",
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
}

export function formatValueWithUnit(
  value: number | string | null | undefined,
  unit: string | null | undefined
): string {
  if (value === null || value === undefined || value === "") return "—";
  const formatted =
    typeof value === "number" ? value.toLocaleString("en-IN") : String(value);
  return unit ? `${formatted} ${unit}` : formatted;
}

export function truncateHash(hash: string, edge = 8): string {
  if (hash.length <= edge * 2 + 3) return hash;
  return `${hash.slice(0, edge)}...${hash.slice(-edge)}`;
}
