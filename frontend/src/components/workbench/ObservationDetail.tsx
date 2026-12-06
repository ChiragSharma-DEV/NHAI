import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  BookOpen,
  Bot,
  Check,
  CheckCircle2,
  ExternalLink,
  History,
  Lock,
  RotateCcw,
  ShieldAlert,
  X,
} from "lucide-react";
import { api, normalizeError } from "@/api/client";
import { SeverityBadge } from "@/components/SeverityBadge";
import { ObsStatusBadge } from "@/components/StatusChip";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";
import {
  CATEGORY_LABELS,
  cn,
  formatDateTime,
  formatValueWithUnit,
  ROLE_LABELS,
  SEVERITY_LABELS,
  SEVERITY_ORDER,
} from "@/lib/utils";
import {
  canRoleDecideObservation,
  MIN_DECISION_REASON_LENGTH,
  validateDecisionForm,
} from "@/lib/validation";
import { useAppContext } from "@/state/app-context";
import type {
  Action,
  Evidence,
  Observation,
  Severity,
} from "@/types/api";
import type { ApiErrorDetail } from "@/types/frontend";

interface ObservationDetailProps {
  observation: Observation | null;
  evidenceById: Record<string, Evidence>;
  onJumpToEvidence: (evidenceId: string) => void;
  requestedAction: { action: Action; nonce: number } | null;
}

export function ObservationDetail({
  observation,
  evidenceById,
  onJumpToEvidence,
  requestedAction,
}: ObservationDetailProps) {
  const queryClient = useQueryClient();
  const { actingRole, actorName } = useAppContext();

  const [selectedAction, setSelectedAction] = useState<Action | null>(null);
  const [reason, setReason] = useState("");
  const [newSeverity, setNewSeverity] = useState<Severity>("major");
  const [submitError, setSubmitError] = useState<ApiErrorDetail | null>(null);
  const [showValidation, setShowValidation] = useState(false);

  const reasonRef = useRef<HTMLTextAreaElement | null>(null);

  // Reset form state when switching observation
  useEffect(() => {
    setSelectedAction(null);
    setReason("");
    setNewSeverity(
      observation?.severity === "critical" ? "major" : observation?.severity ?? "major"
    );
    setSubmitError(null);
    setShowValidation(false);
  }, [observation?.id, observation?.severity]);

  // Handle keyboard shortcut requests (A, R, O) from Workbench
  useEffect(() => {
    if (!requestedAction || !observation || observation.decision !== null) return;
    const roleCheck = canRoleDecideObservation(observation.severity, actingRole);
    if (!roleCheck.allowed) return;

    setSelectedAction(requestedAction.action);
    setSubmitError(null);
    setShowValidation(false);

    if (requestedAction.action === "reject" || requestedAction.action === "override") {
      setTimeout(() => {
        reasonRef.current?.focus();
      }, 0);
    }
  }, [requestedAction, observation, actingRole]);

  const precedentsQuery = useQuery({
    queryKey: ["precedents", observation?.id],
    queryFn: () => api.getPrecedents(observation!.id),
    enabled: Boolean(observation && observation.precedent_count > 0),
  });

  const decisionMutation = useMutation({
    mutationFn: (payload: {
      obsId: string;
      action: Action;
      reason: string | null;
      new_severity: Severity | null;
    }) =>
      api.submitDecision(payload.obsId, {
        action: payload.action,
        reason: payload.reason,
        new_severity: payload.new_severity,
        actor_name: actorName,
        actor_role: actingRole,
      }),
    onSuccess: (updatedObs) => {
      queryClient.setQueryData<Observation[]>(
        ["observations", updatedObs.run_id],
        (prev) =>
          prev
            ? prev.map((o) => (o.id === updatedObs.id ? updatedObs : o))
            : prev
      );
      void queryClient.invalidateQueries({
        queryKey: ["observations", updatedObs.run_id],
      });
      void queryClient.invalidateQueries({ queryKey: ["runs"] });
      void queryClient.invalidateQueries({ queryKey: ["audit"] });
      setSelectedAction(null);
      setReason("");
      setSubmitError(null);
      setShowValidation(false);
    },
    onError: (err) => {
      setSubmitError(normalizeError(err));
    },
  });

  if (!observation) {
    return (
      <div className="flex h-full items-center justify-center bg-card p-6 text-center text-xs text-muted-foreground">
        Select an observation from the left queue to inspect evidence, clauses, and record an officer decision.
      </div>
    );
  }

  const rolePermission = canRoleDecideObservation(
    observation.severity,
    actingRole
  );
  const alreadyDecided = observation.decision !== null;
  const controlsDisabled = alreadyDecided || !rolePermission.allowed;

  const activeValidation = selectedAction
    ? validateDecisionForm({
        action: selectedAction,
        reason,
        newSeverity: selectedAction === "override" ? newSeverity : null,
        actorRole: actingRole,
        observation,
      })
    : null;

  const handleSubmitDecision = (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedAction) return;
    setShowValidation(true);
    setSubmitError(null);

    const check = validateDecisionForm({
      action: selectedAction,
      reason,
      newSeverity: selectedAction === "override" ? newSeverity : null,
      actorRole: actingRole,
      observation,
    });

    if (!check.valid) return;

    decisionMutation.mutate({
      obsId: observation.id,
      action: selectedAction,
      reason: reason.trim() || null,
      new_severity: selectedAction === "override" ? newSeverity : null,
    });
  };

  const renderEvidenceLinks = (evIds: string[]) => {
    if (evIds.length === 0) {
      return <span className="text-[11px] text-muted-foreground">Rule baseline</span>;
    }
    return (
      <div className="flex flex-wrap gap-1">
        {evIds.map((evId) => {
          const ev = evidenceById[evId];
          return (
            <button
              key={evId}
              type="button"
              onClick={() => onJumpToEvidence(evId)}
              className="inline-flex items-center gap-1 rounded border border-primary/30 bg-accent px-1.5 py-0.5 font-mono text-[11px] font-medium text-primary hover:bg-primary/15 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              title={ev ? `Jump to ${ev.document_id} p.${ev.page}` : `Jump to ${evId}`}
            >
              <span>{evId.replace(/^EV-DOC-[a-z0-9]+-/i, "EV-")}</span>
              {ev ? <span className="text-[10px]">p.{ev.page}</span> : null}
              <ExternalLink className="h-2.5 w-2.5" aria-hidden="true" />
            </button>
          );
        })}
      </div>
    );
  };

  const renderActionButton = (
    action: Action,
    label: string,
    shortcut: string,
    icon: React.ReactNode
  ) => {
    const isActive = selectedAction === action;
    const btn = (
      <Button
        type="button"
        variant={isActive ? "default" : "outline"}
        size="sm"
        disabled={controlsDisabled || decisionMutation.isPending}
        onClick={() => {
          setSelectedAction(action);
          setSubmitError(null);
          setShowValidation(false);
        }}
        className="flex-1 justify-center"
        aria-pressed={isActive}
      >
        {icon}
        <span>{label}</span>
        <kbd className="ml-1 rounded border border-current/25 px-1 text-[10px] font-mono opacity-80">
          {shortcut}
        </kbd>
      </Button>
    );

    if (!rolePermission.allowed && !alreadyDecided) {
      return (
        <Tooltip>
          <TooltipTrigger asChild>
            <span className="flex flex-1" tabIndex={0}>
              {btn}
            </span>
          </TooltipTrigger>
          <TooltipContent>{rolePermission.message}</TooltipContent>
        </Tooltip>
      );
    }

    return btn;
  };

  return (
    <TooltipProvider delayDuration={150}>
      <div className="flex h-full flex-col overflow-y-auto bg-card">
        {/* Observation Header */}
        <div className="space-y-2 border-b border-border bg-secondary/30 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-1.5">
              <SeverityBadge severity={observation.severity} />
              <ObsStatusBadge status={observation.status} />
              <Badge variant="outline">
                {CATEGORY_LABELS[observation.category]}
              </Badge>
            </div>
            <span className="font-mono text-[11px] text-muted-foreground">
              {observation.rule_id}
            </span>
          </div>

          <h2 className="text-sm font-semibold leading-snug text-foreground">
            {observation.title}
          </h2>

          {/* Mandatory AI-generated governance notice */}
          <div
            className={cn(
              "flex items-center gap-2 rounded border px-2.5 py-1.5 text-xs",
              observation.status === "open"
                ? "border-blue-200 bg-blue-50 text-blue-950"
                : "border-border bg-secondary text-foreground"
            )}
          >
            <Bot className="h-3.5 w-3.5 shrink-0 text-primary" aria-hidden="true" />
            <span className="font-medium">
              {observation.status === "open"
                ? "AI-generated, pending officer review"
                : "AI-generated finding — officer decision recorded"}
            </span>
            <span className="ml-auto font-mono text-[11px] text-muted-foreground">
              Confidence: {observation.confidence}
            </span>
          </div>
        </div>

        {/* Body Sections */}
        <div className="flex-1 space-y-4 p-4">
          {/* Summary */}
          <section className="space-y-1">
            <h3 className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
              Finding Summary
            </h3>
            <p className="text-xs leading-relaxed text-foreground">
              {observation.summary}
            </p>
          </section>

          {/* Expected vs Found Comparison Table */}
          <section className="space-y-1.5">
            <h3 className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
              Expected vs Found
            </h3>
            <div className="overflow-hidden rounded border border-border">
              <table className="w-full border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-border bg-secondary/50 text-[11px] font-semibold text-muted-foreground">
                    <th className="w-24 px-3 py-1.5">Aspect</th>
                    <th className="px-3 py-1.5">Value</th>
                    <th className="px-3 py-1.5">Evidence</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  <tr>
                    <td className="px-3 py-2 font-medium text-muted-foreground">
                      Expected
                    </td>
                    <td className="px-3 py-2 font-mono text-[11px] tabular-nums text-foreground">
                      {observation.expected
                        ? formatValueWithUnit(
                            observation.expected.value,
                            observation.expected.unit
                          )
                        : "—"}
                    </td>
                    <td className="px-3 py-2">
                      {renderEvidenceLinks(
                        observation.expected?.evidence_ids ?? []
                      )}
                    </td>
                  </tr>
                  <tr>
                    <td className="px-3 py-2 font-medium text-muted-foreground">
                      Found
                    </td>
                    <td className="px-3 py-2 font-mono text-[11px] font-semibold tabular-nums text-foreground">
                      {observation.found
                        ? formatValueWithUnit(
                            observation.found.value,
                            observation.found.unit
                          )
                        : "—"}
                    </td>
                    <td className="px-3 py-2">
                      {renderEvidenceLinks(observation.found?.evidence_ids ?? [])}
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>

            {observation.evidence_ids.length > 0 ? (
              <div className="flex flex-wrap items-center gap-1.5 pt-1">
                <span className="text-[11px] font-medium text-muted-foreground">
                  All citations:
                </span>
                {renderEvidenceLinks(observation.evidence_ids)}
              </div>
            ) : null}
          </section>

          {/* Clause References */}
          <section className="space-y-1.5">
            <div className="flex items-center gap-1.5">
              <BookOpen className="h-3.5 w-3.5 text-muted-foreground" aria-hidden="true" />
              <h3 className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
                Clause References
              </h3>
            </div>
            {observation.clause_refs.length === 0 ? (
              <p className="text-xs text-muted-foreground">
                No IRC / MoRTH code clause attached to this rule.
              </p>
            ) : (
              <ul className="space-y-1.5">
                {observation.clause_refs.map((ref, idx) => (
                  <li
                    key={`${ref.code}-${ref.clause}-${idx}`}
                    className="flex flex-wrap items-center justify-between gap-2 rounded border border-border bg-secondary/20 px-3 py-2 text-xs"
                  >
                    <div>
                      <span className="font-semibold text-foreground">
                        {ref.code}
                      </span>{" "}
                      <span className="font-mono text-[11px] text-foreground">
                        {ref.clause}
                      </span>{" "}
                      <span className="text-[11px] text-muted-foreground">
                        ({ref.edition})
                      </span>
                    </div>
                    {ref.verified ? (
                      <Badge variant="success">
                        <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                        Verified in pack
                      </Badge>
                    ) : (
                      <Badge variant="warning">
                        <AlertTriangle className="h-3 w-3" aria-hidden="true" />
                        clause to be verified
                      </Badge>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </section>

          {/* Suggested Action */}
          <section className="space-y-1">
            <h3 className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
              Suggested Action
            </h3>
            <div className="rounded border border-border bg-secondary/30 p-3 text-xs leading-relaxed text-foreground">
              {observation.suggested_action}
            </div>
          </section>

          {/* Precedent Card */}
          {observation.precedent_count > 0 ? (
            <section className="space-y-2 rounded border border-blue-200 bg-blue-50/50 p-3">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-1.5">
                  <History className="h-3.5 w-3.5 text-primary" aria-hidden="true" />
                  <h3 className="text-xs font-semibold text-foreground">
                    Precedent Memory ({observation.precedent_count})
                  </h3>
                </div>
                <span className="text-[11px] text-muted-foreground">
                  Matched prior decisions
                </span>
              </div>
              {precedentsQuery.isLoading ? (
                <p className="text-xs text-muted-foreground">
                  Loading precedents...
                </p>
              ) : precedentsQuery.isError ? (
                <p className="text-xs text-red-700">
                  Could not load precedents:{" "}
                  {normalizeError(precedentsQuery.error).message}
                </p>
              ) : (
                <div className="space-y-2">
                  {(precedentsQuery.data ?? []).map((p) => (
                    <div
                      key={p.observation_id}
                      className="rounded border border-border bg-card p-2.5 text-xs"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-mono text-[11px] font-semibold text-foreground">
                          {p.observation_id}
                        </span>
                        <div className="flex items-center gap-1.5">
                          <Badge variant="outline">
                            {p.match_basis === "rule_and_structure_type"
                              ? "Rule + Structure Type"
                              : "Rule Only"}
                          </Badge>
                          <Badge variant="secondary">
                            {p.action.toUpperCase()} by {ROLE_LABELS[p.actor_role]}
                          </Badge>
                        </div>
                      </div>
                      {p.reason ? (
                        <p className="mt-1 text-xs text-foreground">{p.reason}</p>
                      ) : null}
                      <div className="mt-1 text-[10px] text-muted-foreground">
                        Decided {formatDateTime(p.decided_at)}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>
          ) : null}

          {/* Officer Decision Panel */}
          <section className="space-y-3 border-t border-border pt-4">
            <div className="flex items-center justify-between">
              <h3 className="text-[11px] font-semibold uppercase tracking-wide text-muted-foreground">
                Officer Decision
              </h3>
              <span className="text-[11px] text-muted-foreground">
                Role: <strong className="text-foreground">{ROLE_LABELS[actingRole]}</strong>
              </span>
            </div>

            {alreadyDecided && observation.decision ? (
              <div className="space-y-1.5 rounded border border-border bg-secondary/30 p-3 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-foreground">
                    Decision: {observation.decision.action.toUpperCase()}
                    {observation.decision.new_severity
                      ? ` -> ${SEVERITY_LABELS[observation.decision.new_severity]}`
                      : ""}
                  </span>
                  <span className="font-mono text-[11px] text-muted-foreground">
                    {formatDateTime(observation.decision.decided_at)}
                  </span>
                </div>
                <div className="text-[11px] text-muted-foreground">
                  Officer: {observation.decision.actor_name} (
                  {ROLE_LABELS[observation.decision.actor_role]})
                </div>
                {observation.decision.reason ? (
                  <p className="pt-1 text-xs text-foreground">
                    {observation.decision.reason}
                  </p>
                ) : null}
              </div>
            ) : (
              <>
                {!rolePermission.allowed ? (
                  <div
                    className="flex items-start gap-2 rounded border border-red-300 bg-red-50 p-2.5 text-xs text-red-950"
                    role="note"
                  >
                    <Lock className="mt-0.5 h-3.5 w-3.5 shrink-0 text-red-700" aria-hidden="true" />
                    <span>{rolePermission.message}</span>
                  </div>
                ) : null}

                <div className="flex items-center gap-2">
                  {renderActionButton(
                    "accept",
                    "Accept",
                    "A",
                    <Check className="h-3.5 w-3.5" aria-hidden="true" />
                  )}
                  {renderActionButton(
                    "reject",
                    "Reject",
                    "R",
                    <X className="h-3.5 w-3.5" aria-hidden="true" />
                  )}
                  {renderActionButton(
                    "override",
                    "Override",
                    "O",
                    <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
                  )}
                </div>

                {selectedAction ? (
                  <form onSubmit={handleSubmitDecision} className="space-y-3 rounded border border-border bg-secondary/20 p-3">
                    {selectedAction === "override" ? (
                      <div className="space-y-1">
                        <label
                          htmlFor="override-severity-select"
                          className="block text-xs font-medium text-foreground"
                        >
                          New Severity
                        </label>
                        <select
                          id="override-severity-select"
                          value={newSeverity}
                          onChange={(e) =>
                            setNewSeverity(e.target.value as Severity)
                          }
                          className="h-8 w-full rounded border border-input bg-card px-2 text-xs text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                        >
                          {SEVERITY_ORDER.map((sev) => (
                            <option key={sev} value={sev}>
                              {SEVERITY_LABELS[sev]}
                            </option>
                          ))}
                        </select>
                        {showValidation && activeValidation?.severityError ? (
                          <p className="text-[11px] font-medium text-red-700">
                            {activeValidation.severityError}
                          </p>
                        ) : null}
                      </div>
                    ) : null}

                    <div className="space-y-1">
                      <div className="flex items-center justify-between">
                        <label
                          htmlFor="decision-reason-input"
                          className="text-xs font-medium text-foreground"
                        >
                          {selectedAction === "accept"
                            ? "Reason / Note (optional)"
                            : `Reason (minimum ${MIN_DECISION_REASON_LENGTH} characters)`}
                        </label>
                        {selectedAction !== "accept" ? (
                          <span className="font-mono text-[11px] tabular-nums text-muted-foreground">
                            {reason.trim().length}/{MIN_DECISION_REASON_LENGTH}
                          </span>
                        ) : null}
                      </div>
                      <Textarea
                        id="decision-reason-input"
                        ref={reasonRef}
                        value={reason}
                        onChange={(e) => setReason(e.target.value)}
                        placeholder={
                          selectedAction === "accept"
                            ? "Optional review note for audit ledger..."
                            : "Enter technical justification (at least 10 characters)..."
                        }
                      />
                      {showValidation && activeValidation?.reasonError ? (
                        <p className="text-[11px] font-medium text-red-700" role="alert">
                          {activeValidation.reasonError}
                        </p>
                      ) : null}
                    </div>

                    {submitError ? (
                      <div
                        className="flex items-start gap-2 rounded border border-red-300 bg-red-50 p-2 text-xs text-red-900"
                        role="alert"
                      >
                        <ShieldAlert className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                        <div>
                          <span className="font-mono font-semibold">
                            {submitError.code}:
                          </span>{" "}
                          {submitError.message}
                        </div>
                      </div>
                    ) : null}

                    <div className="flex items-center justify-end gap-2">
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        onClick={() => {
                          setSelectedAction(null);
                          setSubmitError(null);
                        }}
                      >
                        Cancel
                      </Button>
                      <Button
                        type="submit"
                        size="sm"
                        disabled={decisionMutation.isPending || controlsDisabled}
                      >
                        {decisionMutation.isPending
                          ? "Recording..."
                          : `Confirm ${selectedAction.charAt(0).toUpperCase() + selectedAction.slice(1)}`}
                      </Button>
                    </div>
                  </form>
                ) : null}
              </>
            )}
          </section>
        </div>
      </div>
    </TooltipProvider>
  );
}
