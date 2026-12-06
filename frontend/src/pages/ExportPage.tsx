import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { FileSpreadsheet, FileText } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { api } from "@/api/client";
import { ExportActions } from "@/components/ExportActions";
import { MockMarker } from "@/components/MockMarker";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { RunStatusChip } from "@/components/StatusChip";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { formatDateTime, USE_MOCKS } from "@/lib/utils";
import { useAppContext } from "@/state/app-context";
import type { ApiErrorDetail } from "@/types/frontend";

export function ExportPage() {
  const { runId: routeRunId } = useParams<{ runId?: string }>();
  const { activeRunId } = useAppContext();
  const runId = routeRunId ?? activeRunId;
  const [exportError, setExportError] = useState<ApiErrorDetail | null>(null);

  const runQuery = useQuery({
    queryKey: ["run", runId],
    queryFn: () => api.getRun(runId!),
    enabled: Boolean(runId),
  });

  if (!runId) {
    return (
      <div className="p-6">
        <EmptyState
          title="No appraisal run selected"
          description="Select a completed DPR run before generating PDF or XLSX annexures."
          action={
            <Button asChild>
              <Link to="/runs">Go to Runs</Link>
            </Button>
          }
        />
      </div>
    );
  }

  if (runQuery.isLoading) {
    return (
      <div className="p-6">
        <LoadingState label="Loading run export summary..." rows={4} />
      </div>
    );
  }

  if (runQuery.isError) {
    return (
      <div className="p-6">
        <ErrorState
          error={runQuery.error}
          onRetry={() => void runQuery.refetch()}
          title="Failed to load run details for export"
        />
      </div>
    );
  }

  const run = runQuery.data;
  if (!run) {
    return (
      <div className="p-6">
        <EmptyState
          title="Run not found"
          description="The requested appraisal run could not be located."
        />
      </div>
    );
  }

  const notReady = run.status !== "ready";

  return (
    <div className="mx-auto w-full max-w-[1100px] space-y-6 p-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-lg font-semibold text-foreground">
              Annexure Export
            </h1>
            {USE_MOCKS ? <MockMarker /> : null}
          </div>
          <p className="text-xs text-muted-foreground">
            Generate official appraisal annexures in PDF and XLSX formats containing observations, evidence citations, officer decisions, and coverage summary.
          </p>
        </div>
        <ExportActions
          runId={run.id}
          disabled={notReady}
          onError={setExportError}
        />
      </div>

      {exportError ? (
        <ErrorState
          error={exportError}
          title="Annexure export failed"
          onRetry={() => setExportError(null)}
        />
      ) : null}

      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <CardTitle>{run.name}</CardTitle>
            <RunStatusChip status={run.status} />
          </div>
        </CardHeader>
        <CardContent className="space-y-4 text-xs">
          {notReady ? (
            <div className="rounded border border-amber-300 bg-amber-50 p-3 text-amber-950">
              Export is available once the appraisal run reaches <strong>Ready</strong> status. Current status: <strong>{run.status}</strong>.
            </div>
          ) : null}

          <div className="grid grid-cols-2 gap-4 sm:grid-cols-5">
            <div className="rounded border border-border bg-secondary/30 p-3">
              <div className="text-[11px] text-muted-foreground">Documents</div>
              <div className="mt-1 font-mono text-lg font-semibold tabular-nums">
                {run.document_count}
              </div>
            </div>
            <div className="rounded border border-border bg-red-50/70 p-3">
              <div className="text-[11px] text-red-900">Critical</div>
              <div className="mt-1 font-mono text-lg font-semibold tabular-nums text-red-900">
                {run.counts.critical}
              </div>
            </div>
            <div className="rounded border border-border bg-orange-50/70 p-3">
              <div className="text-[11px] text-orange-900">Major</div>
              <div className="mt-1 font-mono text-lg font-semibold tabular-nums text-orange-900">
                {run.counts.major}
              </div>
            </div>
            <div className="rounded border border-border bg-amber-50/70 p-3">
              <div className="text-[11px] text-amber-900">Minor</div>
              <div className="mt-1 font-mono text-lg font-semibold tabular-nums text-amber-900">
                {run.counts.minor}
              </div>
            </div>
            <div className="rounded border border-border bg-secondary/30 p-3">
              <div className="text-[11px] text-muted-foreground">Coverage</div>
              <div className="mt-1 font-mono text-lg font-semibold tabular-nums">
                {run.coverage_percent !== null
                  ? `${run.coverage_percent.toFixed(1)}%`
                  : "—"}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 pt-2 sm:grid-cols-2">
            <div className="rounded border border-border p-4 space-y-2">
              <div className="flex items-center gap-2 font-semibold text-foreground">
                <FileText className="h-4 w-4 text-primary" aria-hidden="true" />
                <span>PDF Appraisal Annexure</span>
              </div>
              <p className="text-muted-foreground">
                Formatted executive summary, severity breakdown, clause citations, evidence references, and officer decisions for tender/appraisal docket attachment.
              </p>
            </div>
            <div className="rounded border border-border p-4 space-y-2">
              <div className="flex items-center gap-2 font-semibold text-foreground">
                <FileSpreadsheet className="h-4 w-4 text-primary" aria-hidden="true" />
                <span>XLSX Technical Register</span>
              </div>
              <p className="text-muted-foreground">
                Structured multi-sheet workbook with observation register, reconciliation table, coverage certificate units, and decision audit trail.
              </p>
            </div>
          </div>

          <div className="font-mono text-[11px] text-muted-foreground">
            Run ID: {run.id} · Finished: {formatDateTime(run.finished_at)}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
