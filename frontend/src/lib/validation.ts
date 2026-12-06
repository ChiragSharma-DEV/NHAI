import type { Action, DocKind, Observation, Role, Severity } from "@/types/api";

export const MIN_DECISION_REASON_LENGTH = 10;

export interface DecisionFormInput {
  action: Action;
  reason: string;
  newSeverity: Severity | null;
  actorRole: Role;
  observation: Pick<Observation, "severity" | "decision" | "status">;
}

export interface DecisionValidationResult {
  valid: boolean;
  reasonError: string | null;
  severityError: string | null;
  permissionError: string | null;
  conflictError: string | null;
}

/**
 * Checks whether the current acting role is allowed to make a decision on an observation.
 * Per CONTRACT.md Section 4:
 *   "Any change to a critical observation requires actor_role = approver, else 403 FORBIDDEN."
 */
export function canRoleDecideObservation(
  severity: Severity,
  actorRole: Role
): { allowed: boolean; message: string | null } {
  if (severity === "critical" && actorRole !== "approver") {
    return {
      allowed: false,
      message:
        "Critical observations can only be decided by an Approver. Switch 'Acting as' role to Approver.",
    };
  }
  return { allowed: true, message: null };
}

/**
 * Validates officer decision submission against CONTRACT.md Section 4 rules:
 * - reject and override need a reason of at least 10 characters.
 * - override needs new_severity.
 * - Any change to a critical observation requires actor_role = approver.
 * - A second decision on the same observation is 409 CONFLICT.
 */
export function validateDecisionForm(
  input: DecisionFormInput
): DecisionValidationResult {
  const conflictError =
    input.observation.decision !== null
      ? "A decision has already been recorded for this observation."
      : null;

  const roleCheck = canRoleDecideObservation(
    input.observation.severity,
    input.actorRole
  );
  const permissionError = roleCheck.allowed ? null : roleCheck.message;

  const trimmedReason = input.reason.trim();
  let reasonError: string | null = null;
  if (
    (input.action === "reject" || input.action === "override") &&
    trimmedReason.length < MIN_DECISION_REASON_LENGTH
  ) {
    reasonError = `A reason of at least ${MIN_DECISION_REASON_LENGTH} characters is required to ${input.action} an observation (${trimmedReason.length}/${MIN_DECISION_REASON_LENGTH}).`;
  }

  let severityError: string | null = null;
  if (input.action === "override" && !input.newSeverity) {
    severityError = "Select a new severity when overriding an observation.";
  }

  const valid =
    !conflictError && !permissionError && !reasonError && !severityError;

  return {
    valid,
    reasonError,
    severityError,
    permissionError,
    conflictError,
  };
}

/**
 * Auto-detects document kind from filename heuristics (user-overridable on upload).
 */
export function detectDocKindFromFilename(filename: string): DocKind {
  const lower = filename.toLowerCase();
  if (lower.endsWith(".dxf") || lower.endsWith(".dwg")) {
    return "drawing";
  }
  if (
    lower.includes("boq") ||
    lower.includes("bill_of_quantities") ||
    lower.includes("bill-of-quantities") ||
    lower.includes("quantities")
  ) {
    return "boq";
  }
  if (
    lower.includes("schedule") ||
    lower.includes("annex") ||
    lower.includes("appendix")
  ) {
    return "schedule";
  }
  if (
    lower.includes("gad") ||
    lower.includes("drawing") ||
    lower.includes("alignment") ||
    lower.includes("plan_profile")
  ) {
    return "drawing";
  }
  if (
    lower.includes("irc") ||
    lower.includes("morth") ||
    lower.includes("standard") ||
    lower.includes("manual") ||
    lower.includes("reference") ||
    lower.includes("code")
  ) {
    return "reference";
  }
  if (
    lower.includes("dpr") ||
    lower.includes("report") ||
    lower.includes("vol") ||
    lower.includes("main")
  ) {
    return "dpr_report";
  }
  return "other";
}
