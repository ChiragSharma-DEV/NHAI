import { describe, expect, it } from "vitest";
import {
  canRoleDecideObservation,
  detectDocKindFromFilename,
  validateDecisionForm,
} from "@/lib/validation";

describe("canRoleDecideObservation", () => {
  it("blocks analyst and principal_expert from deciding critical observations", () => {
    expect(canRoleDecideObservation("critical", "analyst").allowed).toBe(false);
    expect(
      canRoleDecideObservation("critical", "principal_expert").allowed
    ).toBe(false);
    expect(canRoleDecideObservation("critical", "approver").allowed).toBe(true);
  });

  it("allows analyst and principal_expert to decide non-critical observations", () => {
    expect(canRoleDecideObservation("major", "analyst").allowed).toBe(true);
    expect(canRoleDecideObservation("minor", "principal_expert").allowed).toBe(
      true
    );
    expect(canRoleDecideObservation("advisory", "analyst").allowed).toBe(true);
  });
});

describe("validateDecisionForm", () => {
  const openMajorObs = {
    severity: "major" as const,
    status: "open" as const,
    decision: null,
  };

  const openCriticalObs = {
    severity: "critical" as const,
    status: "open" as const,
    decision: null,
  };

  it("allows accept without a mandatory reason on major observations", () => {
    const res = validateDecisionForm({
      action: "accept",
      reason: "",
      newSeverity: null,
      actorRole: "analyst",
      observation: openMajorObs,
    });
    expect(res.valid).toBe(true);
    expect(res.reasonError).toBeNull();
  });

  it("requires at least 10 trimmed characters for reject", () => {
    const shortRes = validateDecisionForm({
      action: "reject",
      reason: "   too short   ",
      newSeverity: null,
      actorRole: "analyst",
      observation: openMajorObs,
    });
    expect(shortRes.valid).toBe(false);
    expect(shortRes.reasonError).toContain("at least 10 characters");

    const okRes = validateDecisionForm({
      action: "reject",
      reason: "Verified against GAD sheet 4; culvert is retained.",
      newSeverity: null,
      actorRole: "analyst",
      observation: openMajorObs,
    });
    expect(okRes.valid).toBe(true);
  });

  it("requires both newSeverity and >= 10 char reason for override", () => {
    const missingSev = validateDecisionForm({
      action: "override",
      reason: "Valid justification exceeding ten chars.",
      newSeverity: null,
      actorRole: "principal_expert",
      observation: openMajorObs,
    });
    expect(missingSev.valid).toBe(false);
    expect(missingSev.severityError).not.toBeNull();

    const validOverride = validateDecisionForm({
      action: "override",
      reason: "Downgraded to minor after hydraulic note check.",
      newSeverity: "minor",
      actorRole: "principal_expert",
      observation: openMajorObs,
    });
    expect(validOverride.valid).toBe(true);
  });

  it("rejects non-approver decisions on critical observations", () => {
    const res = validateDecisionForm({
      action: "accept",
      reason: "",
      newSeverity: null,
      actorRole: "principal_expert",
      observation: openCriticalObs,
    });
    expect(res.valid).toBe(false);
    expect(res.permissionError).toContain("Approver");
  });

  it("rejects duplicate decisions on already-decided observations (409 conflict)", () => {
    const res = validateDecisionForm({
      action: "accept",
      reason: "",
      newSeverity: null,
      actorRole: "approver",
      observation: {
        severity: "major",
        status: "accepted",
        decision: {
          action: "accept",
          reason: null,
          new_severity: null,
          actor_name: "Officer",
          actor_role: "analyst",
          decided_at: "2026-12-06T10:00:00Z",
        },
      },
    });
    expect(res.valid).toBe(false);
    expect(res.conflictError).toContain("already been recorded");
  });
});

describe("detectDocKindFromFilename", () => {
  it("detects expected DPR pack file kinds", () => {
    expect(detectDocKindFromFilename("Vol_I_Main_DPR_Report.pdf")).toBe(
      "dpr_report"
    );
    expect(detectDocKindFromFilename("Schedule_B_Structures.xlsx")).toBe(
      "schedule"
    );
    expect(detectDocKindFromFilename("Package_BOQ_Abstract.xlsx")).toBe("boq");
    expect(detectDocKindFromFilename("Alignment_Plan.dxf")).toBe("drawing");
    expect(detectDocKindFromFilename("IRC_SP_84_2019.pdf")).toBe("reference");
    expect(detectDocKindFromFilename("misc_notes.pdf")).toBe("other");
  });
});
