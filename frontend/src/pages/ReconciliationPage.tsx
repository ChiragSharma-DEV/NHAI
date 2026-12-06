import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  ExternalLink,
  HelpCircle,
  Search,
} from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { api } from "@/api/client";
import { MockMarker } from "@/components/MockMarker";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { cn, DOC_KIND_LABELS, USE_MOCKS } from "@/lib/utils";
import { useAppContext } from "@/state/app-context";
import type { ReconStatus } from "@/types/api";

const STATUS_META: Record<
  ReconStatus,
  { label: string; icon: typeof CheckCircle2; badgeClass: string }
> = {
  match: {
    label: "Match",
    icon: CheckCircle2,
    badgeClass: "border-emerald-300 bg-emerald-50 text-emerald-900",
  },
  mismatch: {
    label: "Mismatch",
    icon: AlertTriangle,
    badgeClass: "border-red-300 bg-red-50 text-red-900",
  },
  missing_in_source: {
    label: "Missing in Source",
    icon: HelpCircle,
    badgeClass: "border-amber-300 bg-amber-50 text-amber-900",
  },
};

export function ReconciliationPage() {
  const { runId: routeRunId } = useParams<{ runId?: string }>();
  const { activeRunId } = useAppContext();
  const runId = routeRunId ?? activeRunId;

  const [statusFilter, setStatusFilter] = useState<ReconStatus | "all">("all");
  const [search, setSearch] = useState("");

  const docsQuery = useQuery({
    queryKey: ["documents", runId],
    queryFn: () => api.listDocuments(runId!),
    enabled: Boolean(runId),
  });

  const reconQuery = useQuery({
    queryKey: ["reconciliation", runId],
    queryFn: () => api.getReconciliation(runId!),
    enabled: Boolean(runId),
  });

  const documents = docsQuery.data ?? [];
  const rows = reconQuery.data ?? [];

  const counts = useMemo(() => {
    const c = { match: 0, mismatch: 0, missing_in_source: 0 };
    for (const r of rows) {
      c[r.status] += 1;
    }
    return c;
  }, [rows]);

  const filteredRows = useMemo(() => {
    const q = search.trim().toLowerCase();
    return rows.filter((row) => {
      if (statusFilter !== "all" && row.status !== statusFilter) return false;
      if (
        q &&
        !row.key.toLowerCase().includes(q) &&
        !row.kind.toLowerCase().includes(q)
      ) {
        return false;
      }
      return true;
    });
  }, [rows, statusFilter, search]);

  if (!runId) {
    return (
      <div className="p-6">
        <EmptyState
          title="No appraisal run selected"
          description="Select a run in the Runs view to inspect cross-document reconciliation."
          action={
            <Button asChild>
              <Link to="/runs">Go to Runs</Link>
            </Button>
          }
        />
      </div>
    );
  }

  if (reconQuery.isLoading || docsQuery.isLoading) {
    return (
      <div className="p-6">
        <LoadingState label="Loading cross-document reconciliation matrix..." rows={6} />
      </div>
    );
  }

  if (reconQuery.isError || docsQuery.isError) {
    return (
      <div className="p-6">
        <ErrorState
          error={reconQuery.error ?? docsQuery.error}
          onRetry={() => {
            void reconQuery.refetch();
            void docsQuery.refetch();
          }}
          title="Failed to load reconciliation table"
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
              Cross-Document Reconciliation
            </h1>
            {USE_MOCKS ? <MockMarker /> : null}
          </div>
          <p className="text-xs text-muted-foreground">
            Side-by-side comparison of structure IDs, spans, chainages, counts, and BOQ totals across uploaded DPR documents. Click any value to inspect its bounding box in the Workbench.
          </p>
        </div>

        {/* Summary Counters */}
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <div className="rounded border border-emerald-300 bg-emerald-50 px-3 py-1.5 font-medium text-emerald-900 tabular-nums">
            Match: <strong>{counts.match}</strong>
          </div>
          <div className="rounded border border-red-300 bg-red-50 px-3 py-1.5 font-medium text-red-900 tabular-nums">
            Mismatch: <strong>{counts.mismatch}</strong>
          </div>
          <div className="rounded border border-amber-300 bg-amber-50 px-3 py-1.5 font-medium text-amber-900 tabular-nums">
            Missing: <strong>{counts.missing_in_source}</strong>
          </div>
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded border border-border bg-card p-3">
        <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="Filter reconciliation status">
          {(["all", "mismatch", "missing_in_source", "match"] as const).map(
            (st) => (
              <button
                key={st}
                type="button"
                onClick={() => setStatusFilter(st)}
                className={cn(
                  "rounded border px-2.5 py-1 text-xs font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                  statusFilter === st
                    ? "border-primary bg-primary text-primary-foreground"
                    : "border-border bg-card text-foreground hover:bg-secondary"
                )}
              >
                {st === "all" ? `All (${rows.length})` : STATUS_META[st].label}
              </button>
            )
          )}
        </div>

        <div className="relative w-64">
          <Search
            className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-muted-foreground"
            aria-hidden="true"
          />
          <Input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Filter by key or kind..."
            className="pl-8"
          />
        </div>
      </div>

      {rows.length === 0 ? (
        <EmptyState
          title="No reconciliation rows generated"
          description="Process the run's documents to populate cross-document reconciliation comparisons."
        />
      ) : filteredRows.length === 0 ? (
        <EmptyState
          title="No matching rows"
          description="Clear the status filter or search query to view all reconciliation rows."
        />
      ) : (
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <CardTitle>Reconciliation Matrix ({filteredRows.length})</CardTitle>
              {USE_MOCKS ? <MockMarker /> : null}
            </div>
          </CardHeader>
          <CardContent className="p-0 overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-border bg-secondary/50 text-[11px] font-semibold text-muted-foreground">
                  <th className="px-4 py-2.5">Item / Structure Key</th>
                  <th className="px-4 py-2.5">Kind</th>
                  <th className="px-4 py-2.5">Status</th>
                  {documents.map((doc) => (
                    <th key={doc.id} className="px-4 py-2.5">
                      <div className="truncate max-w-[200px] text-foreground">
                        {doc.filename}
                      </div>
                      <div className="font-normal text-[10px]">
                        {DOC_KIND_LABELS[doc.kind]}
                      </div>
                    </th>
                  ))}
                  <th className="px-4 py-2.5 text-right">Evidence</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {filteredRows.map((row) => {
                  const meta = STATUS_META[row.status];
                  const Icon = meta.icon;
                  const firstEv = row.values.find((v) => v.evidence_id);

                  return (
                    <tr key={row.key} className="hover:bg-secondary/30">
                      <td className="px-4 py-2.5 font-semibold text-foreground">
                        {row.key}
                      </td>
                      <td className="px-4 py-2.5 font-mono text-[11px] text-muted-foreground">
                        {row.kind}
                      </td>
                      <td className="px-4 py-2.5">
                        <span
                          className={cn(
                            "inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px] font-medium",
                            meta.badgeClass
                          )}
                        >
                          <Icon className="h-3 w-3 shrink-0" aria-hidden="true" />
                          <span>{meta.label}</span>
                        </span>
                      </td>
                      {documents.map((doc) => {
                        const cell = row.values.find(
                          (v) => v.document_id === doc.id
                        );
                        const hasValue =
                          cell &&
                          cell.value !== null &&
                          cell.value !== undefined &&
                          cell.value !== "";
                        return (
                          <td
                            key={doc.id}
                            className="px-4 py-2.5 font-mono text-[11px] tabular-nums"
                          >
                            {hasValue ? (
                              cell.evidence_id ? (
                                <Link
                                  to={`/runs/${runId}/workbench?ev=${encodeURIComponent(cell.evidence_id)}&doc=${encodeURIComponent(doc.id)}`}
                                  className="inline-flex items-center gap-1 text-primary hover:underline"
                                >
                                  <span>{String(cell.value)}</span>
                                  <ExternalLink className="h-3 w-3" aria-hidden="true" />
                                </Link>
                              ) : (
                                <span>{String(cell.value)}</span>
                              )
                            ) : (
                              <span className="italic text-muted-foreground">
                                Missing
                              </span>
                            )}
                          </td>
                        );
                      })}
                      <td className="px-4 py-2.5 text-right">
                        {firstEv?.evidence_id ? (
                          <Button asChild variant="outline" size="sm" className="h-7">
                            <Link
                              to={`/runs/${runId}/workbench?ev=${encodeURIComponent(firstEv.evidence_id)}&doc=${encodeURIComponent(firstEv.document_id)}`}
                            >
                              Inspect
                              <ExternalLink className="h-3 w-3" aria-hidden="true" />
                            </Link>
                          </Button>
                        ) : (
                          <span className="text-[11px] text-muted-foreground">—</span>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
