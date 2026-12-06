import { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, FileWarning, ShieldCheck } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { api } from "@/api/client";
import { MockMarker } from "@/components/MockMarker";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  cn,
  UNCHECKED_REASON_LABELS,
  USE_MOCKS,
} from "@/lib/utils";
import { useAppContext } from "@/state/app-context";
import type { CoverageUnit, CoverageUnitKind, UncheckedReason } from "@/types/api";

const UNIT_KINDS: CoverageUnitKind[] = [
  "schedule_row",
  "chainage",
  "boq_line",
  "drawing_label",
  "section",
];

const UNIT_KIND_LABELS: Record<CoverageUnitKind, string> = {
  schedule_row: "Schedule Row",
  chainage: "Chainage",
  boq_line: "BOQ Line",
  drawing_label: "Drawing Label",
  section: "DPR Section",
};

const REASON_ORDER: UncheckedReason[] = [
  "unreadable_scan",
  "parse_failed",
  "no_applicable_rule",
  "out_of_scope",
];

function heatCellClass(count: number, maxCount: number): string {
  if (count <= 0) return "bg-slate-50 text-slate-400";
  const ratio = maxCount > 0 ? count / maxCount : 0;
  if (ratio >= 0.75) return "bg-blue-700 text-white font-semibold";
  if (ratio >= 0.45) return "bg-blue-500 text-white font-semibold";
  if (ratio >= 0.2) return "bg-blue-200 text-blue-950 font-medium";
  return "bg-blue-50 text-blue-900 font-medium";
}

export function CoveragePage() {
  const { runId: routeRunId } = useParams<{ runId?: string }>();
  const { activeRunId } = useAppContext();
  const runId = routeRunId ?? activeRunId;

  const coverageQuery = useQuery({
    queryKey: ["coverage", runId],
    queryFn: () => api.getCoverage(runId!),
    enabled: Boolean(runId),
  });

  const obsQuery = useQuery({
    queryKey: ["observations", runId],
    queryFn: () => api.listObservations(runId!),
    enabled: Boolean(runId),
  });

  const coverage = coverageQuery.data;

  const docNameById = useMemo(() => {
    const map: Record<string, string> = {};
    for (const d of coverage?.by_document ?? []) {
      map[d.document_id] = d.filename;
    }
    return map;
  }, [coverage]);

  const groupedUnchecked = useMemo(() => {
    const units = coverage?.unchecked ?? [];
    const groups = new Map<string, CoverageUnit[]>();
    for (const r of REASON_ORDER) groups.set(r, []);
    for (const u of units) {
      const key = u.unchecked_reason ?? "no_applicable_rule";
      const list = groups.get(key) ?? [];
      list.push(u);
      groups.set(key, list);
    }
    return Array.from(groups.entries()).filter(([, items]) => items.length > 0);
  }, [coverage]);

  // Build heatmap rows from rule_unit_matrix (or fallback from observations if backend omits it)
  const heatmapData = useMemo(() => {
    const matrix = coverage?.rule_unit_matrix;
    if (matrix && matrix.length > 0) {
      const byRule = new Map<
        string,
        {
          rule_id: string;
          description: string;
          counts: Record<CoverageUnitKind, number>;
        }
      >();
      let maxCount = 0;

      for (const cell of matrix) {
        maxCount = Math.max(maxCount, cell.checked_count);
        const existing = byRule.get(cell.rule_id) ?? {
          rule_id: cell.rule_id,
          description: cell.rule_description ?? "",
          counts: {
            schedule_row: 0,
            chainage: 0,
            boq_line: 0,
            drawing_label: 0,
            section: 0,
          },
        };
        existing.counts[cell.unit_kind] =
          (existing.counts[cell.unit_kind] ?? 0) + cell.checked_count;
        byRule.set(cell.rule_id, existing);
      }
      return {
        isFallback: false,
        maxCount,
        rows: Array.from(byRule.values()),
      };
    }

    // Fallback: derive rule presence from observations if backend does not return rule_unit_matrix
    const obsList = obsQuery.data ?? [];
    const byRule = new Map<
      string,
      {
        rule_id: string;
        description: string;
        counts: Record<CoverageUnitKind, number>;
      }
    >();
    let maxCount = 0;
    for (const obs of obsList) {
      const existing = byRule.get(obs.rule_id) ?? {
        rule_id: obs.rule_id,
        description: obs.category,
        counts: {
          schedule_row: 0,
          chainage: 0,
          boq_line: 0,
          drawing_label: 0,
          section: 0,
        },
      };
      const inferredKind: CoverageUnitKind =
        obs.category === "arithmetic"
          ? "boq_line"
          : obs.category === "cross_document"
            ? "schedule_row"
            : obs.category === "technical"
              ? "chainage"
              : "section";
      existing.counts[inferredKind] += 1;
      maxCount = Math.max(maxCount, existing.counts[inferredKind]);
      byRule.set(obs.rule_id, existing);
    }
    return {
      isFallback: true,
      maxCount,
      rows: Array.from(byRule.values()),
    };
  }, [coverage, obsQuery.data]);

  if (!runId) {
    return (
      <div className="p-6">
        <EmptyState
          title="No appraisal run selected"
          description="Select a run in the Runs view to inspect its coverage certificate."
          action={
            <Button asChild>
              <Link to="/runs">Go to Runs</Link>
            </Button>
          }
        />
      </div>
    );
  }

  if (coverageQuery.isLoading) {
    return (
      <div className="p-6">
        <LoadingState label="Loading appraisal coverage certificate..." rows={6} />
      </div>
    );
  }

  if (coverageQuery.isError) {
    return (
      <div className="p-6">
        <ErrorState
          error={coverageQuery.error}
          onRetry={() => void coverageQuery.refetch()}
          title="Failed to load coverage certificate"
        />
      </div>
    );
  }

  if (!coverage || coverage.total === 0) {
    return (
      <div className="p-6">
        <EmptyState
          title="No coverage data recorded"
          description="Coverage metrics are generated once the DPR run completes extraction and rule evaluation."
        />
      </div>
    );
  }

  return (
    <div className="mx-auto w-full max-w-[1440px] space-y-6 p-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-lg font-semibold text-foreground">
              Verification Coverage Certificate
            </h1>
            {USE_MOCKS ? <MockMarker /> : null}
          </div>
          <p className="text-xs text-muted-foreground">
            Accounting of extracted engineering units verified by automated rules versus units skipped or requiring manual inspection.
          </p>
        </div>
      </div>

      {/* Certificate Summary Banner */}
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-primary" aria-hidden="true" />
              <CardTitle>Appraisal Coverage Summary</CardTitle>
            </div>
            <Badge variant={coverage.percent >= 80 ? "success" : "warning"}>
              <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
              {coverage.percent.toFixed(1)}% Verified
            </Badge>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
            <div className="rounded border border-border bg-secondary/30 p-3">
              <div className="text-[11px] font-medium text-muted-foreground">
                Total Units Extracted
              </div>
              <div className="mt-1 font-mono text-2xl font-semibold tabular-nums text-foreground">
                {coverage.total}
              </div>
            </div>
            <div className="rounded border border-border bg-secondary/30 p-3">
              <div className="text-[11px] font-medium text-muted-foreground">
                Units Checked
              </div>
              <div className="mt-1 font-mono text-2xl font-semibold tabular-nums text-emerald-800">
                {coverage.checked}
              </div>
            </div>
            <div className="rounded border border-border bg-secondary/30 p-3">
              <div className="text-[11px] font-medium text-muted-foreground">
                Unchecked / Skipped
              </div>
              <div className="mt-1 font-mono text-2xl font-semibold tabular-nums text-amber-800">
                {coverage.total - coverage.checked}
              </div>
            </div>
            <div className="rounded border border-border bg-secondary/30 p-3">
              <div className="text-[11px] font-medium text-muted-foreground">
                Overall Coverage
              </div>
              <div className="mt-1 font-mono text-2xl font-semibold tabular-nums text-primary">
                {coverage.percent.toFixed(1)}%
              </div>
            </div>
          </div>

          {/* Per-document Coverage Breakdown */}
          <div className="overflow-hidden rounded border border-border">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-border bg-secondary/50 text-[11px] font-semibold text-muted-foreground">
                  <th className="px-4 py-2">Document</th>
                  <th className="px-4 py-2 text-right">Checked</th>
                  <th className="px-4 py-2 text-right">Total</th>
                  <th className="w-56 px-4 py-2">Coverage</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {coverage.by_document.map((doc) => (
                  <tr key={doc.document_id}>
                    <td className="px-4 py-2 font-medium text-foreground">
                      {doc.filename}
                      <span className="ml-2 font-mono text-[10px] text-muted-foreground">
                        {doc.document_id}
                      </span>
                    </td>
                    <td className="px-4 py-2 text-right font-mono tabular-nums">
                      {doc.checked}
                    </td>
                    <td className="px-4 py-2 text-right font-mono tabular-nums text-muted-foreground">
                      {doc.total}
                    </td>
                    <td className="px-4 py-2">
                      <div className="flex items-center gap-2">
                        <div className="h-2 flex-1 overflow-hidden rounded bg-secondary">
                          <div
                            className="h-full bg-primary"
                            style={{ width: `${Math.min(100, doc.percent)}%` }}
                          />
                        </div>
                        <span className="w-12 text-right font-mono text-[11px] font-medium tabular-nums">
                          {doc.percent.toFixed(1)}%
                        </span>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </CardContent>
      </Card>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Rules-by-Unit-Kind Heatmap */}
        <div className="lg:col-span-7">
          <Card className="h-full">
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle>Rules by Unit Kind Heatmap</CardTitle>
                {USE_MOCKS ? <MockMarker /> : null}
              </div>
            </CardHeader>
            <CardContent className="space-y-3">
              {heatmapData.isFallback ? (
                <p className="rounded border border-amber-200 bg-amber-50 px-3 py-2 text-[11px] text-amber-950">
                  Showing observation-derived fallback counts; backend{" "}
                  <code>rule_unit_matrix</code> is pending (requested in{" "}
                  <code>docs/requests/FE.md</code>).
                </p>
              ) : null}

              {heatmapData.rows.length === 0 ? (
                <EmptyState
                  title="No rule matrix data"
                  description="No rules were evaluated against extracted units in this run."
                />
              ) : (
                <div className="overflow-x-auto rounded border border-border">
                  <table className="w-full border-collapse text-left text-xs">
                    <thead>
                      <tr className="border-b border-border bg-secondary/50 text-[11px] font-semibold text-muted-foreground">
                        <th className="px-3 py-2">Rule</th>
                        {UNIT_KINDS.map((kind) => (
                          <th key={kind} className="px-2 py-2 text-center">
                            {UNIT_KIND_LABELS[kind]}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border">
                      {heatmapData.rows.map((row) => (
                        <tr key={row.rule_id}>
                          <td className="px-3 py-2">
                            <div className="font-mono text-[11px] font-semibold text-foreground">
                              {row.rule_id}
                            </div>
                            {row.description ? (
                              <div className="text-[11px] text-muted-foreground">
                                {row.description}
                              </div>
                            ) : null}
                          </td>
                          {UNIT_KINDS.map((kind) => {
                            const val = row.counts[kind];
                            return (
                              <td
                                key={kind}
                                className="border-l border-border p-1 text-center"
                              >
                                <div
                                  className={cn(
                                    "rounded px-2 py-1.5 font-mono text-xs tabular-nums",
                                    heatCellClass(val, heatmapData.maxCount)
                                  )}
                                  title={`${row.rule_id} on ${UNIT_KIND_LABELS[kind]}: ${val} units`}
                                >
                                  {val}
                                </div>
                              </td>
                            );
                          })}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        {/* Unchecked Units Grouped by Reason */}
        <div className="lg:col-span-5">
          <Card className="h-full">
            <CardHeader>
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-1.5">
                  <FileWarning className="h-4 w-4 text-amber-700" aria-hidden="true" />
                  <CardTitle>
                    Unchecked Units ({coverage.unchecked.length})
                  </CardTitle>
                </div>
                {USE_MOCKS ? <MockMarker /> : null}
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              {groupedUnchecked.length === 0 ? (
                <EmptyState
                  title="Zero unchecked units"
                  description="100% of extracted units were successfully evaluated."
                />
              ) : (
                groupedUnchecked.map(([reason, items]) => (
                  <div
                    key={reason}
                    className="overflow-hidden rounded border border-border"
                  >
                    <div className="flex items-center justify-between border-b border-border bg-secondary px-3 py-1.5">
                      <span className="text-xs font-semibold text-foreground">
                        {UNCHECKED_REASON_LABELS[reason as UncheckedReason] ??
                          reason}
                      </span>
                      <span className="rounded bg-card px-1.5 py-0.5 font-mono text-[11px] font-semibold tabular-nums">
                        {items.length}
                      </span>
                    </div>
                    <ul className="divide-y divide-border bg-card">
                      {items.map((unit) => (
                        <li key={unit.id} className="px-3 py-2 text-xs">
                          <div className="font-medium text-foreground">
                            {unit.ref}
                          </div>
                          <div className="mt-0.5 flex flex-wrap items-center gap-2 font-mono text-[10px] text-muted-foreground">
                            <span>{UNIT_KIND_LABELS[unit.kind]}</span>
                            <span>·</span>
                            <span>
                              {docNameById[unit.document_id] ?? unit.document_id}
                            </span>
                          </div>
                        </li>
                      ))}
                    </ul>
                  </div>
                ))
              )}
            </CardContent>
          </Card>
        </div>
      </div>
    </div>
  );
}
