import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowRight,
  FileUp,
  FolderPlus,
  Loader2,
  Play,
  Trash2,
  UploadCloud,
} from "lucide-react";
import { Link } from "react-router-dom";
import { api, normalizeError } from "@/api/client";
import { MockMarker } from "@/components/MockMarker";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { RunStatusChip } from "@/components/StatusChip";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  cn,
  DOC_KIND_LABELS,
  formatBytes,
  formatDateTime,
  USE_MOCKS,
} from "@/lib/utils";
import { detectDocKindFromFilename } from "@/lib/validation";
import { useAppContext } from "@/state/app-context";
import type { DocKind } from "@/types/api";
import type { ApiErrorDetail } from "@/types/frontend";

interface StagedFile {
  id: string;
  file: File;
  kind: DocKind;
}

const DOC_KINDS: DocKind[] = [
  "dpr_report",
  "schedule",
  "drawing",
  "boq",
  "reference",
  "other",
];

const PIPELINE_STAGES = [
  "ingest",
  "render",
  "extract",
  "check",
  "explain",
  "persist",
];

export function RunsPage() {
  const queryClient = useQueryClient();
  const { activeRunId, setActiveRunId } = useAppContext();

  const [newRunName, setNewRunName] = useState("");
  const [stagedFiles, setStagedFiles] = useState<StagedFile[]>([]);
  const [isDragging, setIsDragging] = useState(false);
  const [actionError, setActionError] = useState<ApiErrorDetail | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const runsQuery = useQuery({
    queryKey: ["runs"],
    queryFn: api.listRuns,
  });

  const runs = runsQuery.data ?? [];
  const selectedRunId = activeRunId ?? runs[0]?.id ?? null;

  // Poll selected run while processing
  const selectedRunQuery = useQuery({
    queryKey: ["run", selectedRunId],
    queryFn: () => api.getRun(selectedRunId!),
    enabled: Boolean(selectedRunId),
    refetchInterval: (query) =>
      query.state.data?.status === "processing" ? 900 : false,
  });

  // Sync polled run back into runs list & documents when ready
  useEffect(() => {
    const polled = selectedRunQuery.data;
    if (!polled) return;
    queryClient.setQueryData(["runs"], (prev: typeof runs | undefined) =>
      prev ? prev.map((r) => (r.id === polled.id ? polled : r)) : prev
    );
    if (polled.status === "ready" || polled.status === "failed") {
      void queryClient.invalidateQueries({ queryKey: ["documents", polled.id] });
      void queryClient.invalidateQueries({ queryKey: ["observations", polled.id] });
      void queryClient.invalidateQueries({ queryKey: ["audit"] });
    }
  }, [selectedRunQuery.data, queryClient]);

  const docsQuery = useQuery({
    queryKey: ["documents", selectedRunId],
    queryFn: () => api.listDocuments(selectedRunId!),
    enabled: Boolean(selectedRunId),
  });

  const createRunMutation = useMutation({
    mutationFn: (name: string) => api.createRun({ name }),
    onSuccess: (created) => {
      setNewRunName("");
      setActionError(null);
      setActiveRunId(created.id);
      void queryClient.invalidateQueries({ queryKey: ["runs"] });
      void queryClient.invalidateQueries({ queryKey: ["audit"] });
    },
    onError: (err) => setActionError(normalizeError(err)),
  });

  const uploadMutation = useMutation({
    mutationFn: async ({
      runId,
      items,
    }: {
      runId: string;
      items: StagedFile[];
    }) => {
      // Group files by overridden kind so each file receives its assigned kind
      const byKind = new Map<DocKind, File[]>();
      for (const item of items) {
        const list = byKind.get(item.kind) ?? [];
        list.push(item.file);
        byKind.set(item.kind, list);
      }
      for (const [kind, files] of byKind.entries()) {
        await api.uploadDocuments(runId, files, kind);
      }
    },
    onSuccess: () => {
      setStagedFiles([]);
      setActionError(null);
      void queryClient.invalidateQueries({ queryKey: ["runs"] });
      void queryClient.invalidateQueries({ queryKey: ["run", selectedRunId] });
      void queryClient.invalidateQueries({
        queryKey: ["documents", selectedRunId],
      });
      void queryClient.invalidateQueries({ queryKey: ["audit"] });
    },
    onError: (err) => setActionError(normalizeError(err)),
  });

  const processMutation = useMutation({
    mutationFn: (runId: string) => api.processRun(runId),
    onSuccess: (updated) => {
      setActionError(null);
      queryClient.setQueryData(["run", updated.id], updated);
      void queryClient.invalidateQueries({ queryKey: ["runs"] });
      void queryClient.invalidateQueries({ queryKey: ["audit"] });
    },
    onError: (err) => setActionError(normalizeError(err)),
  });

  const stageFiles = (fileList: FileList | File[]) => {
    const incoming = Array.from(fileList).map((file, i) => ({
      id: `${file.name}-${file.size}-${Date.now()}-${i}`,
      file,
      kind: detectDocKindFromFilename(file.name),
    }));
    setStagedFiles((prev) => [...prev, ...incoming]);
  };

  const selectedRun =
    selectedRunQuery.data ??
    runs.find((r) => r.id === selectedRunId) ??
    null;

  return (
    <div className="mx-auto w-full max-w-[1440px] space-y-6 p-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-lg font-semibold text-foreground">
              Appraisal Runs & Document Intake
            </h1>
            {USE_MOCKS ? <MockMarker /> : null}
          </div>
          <p className="text-xs text-muted-foreground">
            Create an appraisal run, upload DPR packs (PDF, XLSX, DXF) with verified document kinds, and monitor pipeline execution.
          </p>
        </div>

        {/* Create Run Inline Form */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (!newRunName.trim()) return;
            createRunMutation.mutate(newRunName.trim());
          }}
          className="flex items-center gap-2"
        >
          <label htmlFor="new-run-name" className="sr-only">
            New Run Name
          </label>
          <Input
            id="new-run-name"
            value={newRunName}
            onChange={(e) => setNewRunName(e.target.value)}
            placeholder="e.g. NH-44 Pkg-II Final DPR"
            className="w-64"
          />
          <Button
            type="submit"
            disabled={!newRunName.trim() || createRunMutation.isPending}
          >
            <FolderPlus className="h-3.5 w-3.5" aria-hidden="true" />
            {createRunMutation.isPending ? "Creating..." : "Create Run"}
          </Button>
        </form>
      </div>

      {actionError ? (
        <ErrorState
          error={actionError}
          title="Run intake operation failed"
          onRetry={() => setActionError(null)}
        />
      ) : null}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left Column: Runs List */}
        <div className="lg:col-span-5">
          <Card>
            <CardHeader>
              <div className="flex items-center justify-between">
                <CardTitle>Appraisal Runs ({runs.length})</CardTitle>
                {USE_MOCKS ? <MockMarker /> : null}
              </div>
            </CardHeader>
            <CardContent className="p-0">
              {runsQuery.isLoading ? (
                <div className="p-4">
                  <LoadingState label="Loading appraisal runs..." rows={3} />
                </div>
              ) : runsQuery.isError ? (
                <div className="p-4">
                  <ErrorState
                    error={runsQuery.error}
                    onRetry={() => void runsQuery.refetch()}
                  />
                </div>
              ) : runs.length === 0 ? (
                <div className="p-4">
                  <EmptyState
                    title="No appraisal runs yet"
                    description="Create a run above to begin uploading a DPR document pack."
                  />
                </div>
              ) : (
                <div className="divide-y divide-border">
                  {runs.map((run) => {
                    const isSelected = run.id === selectedRunId;
                    return (
                      <div
                        key={run.id}
                        className={cn(
                          "flex flex-col gap-2 p-4 transition-colors",
                          isSelected ? "bg-accent/70" : "hover:bg-secondary/40"
                        )}
                      >
                        <div className="flex items-start justify-between gap-2">
                          <button
                            type="button"
                            onClick={() => setActiveRunId(run.id)}
                            className="text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                          >
                            <div className="text-xs font-semibold text-foreground">
                              {run.name}
                            </div>
                            <div className="font-mono text-[11px] text-muted-foreground">
                              {run.id} · {formatDateTime(run.created_at)}
                            </div>
                          </button>
                          <RunStatusChip status={run.status} />
                        </div>

                        <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                          <div className="flex flex-wrap items-center gap-2 font-mono tabular-nums text-muted-foreground">
                            <span>{run.document_count} docs</span>
                            <span>·</span>
                            <span className="text-red-800">
                              Crit {run.counts.critical}
                            </span>
                            <span className="text-orange-800">
                              Maj {run.counts.major}
                            </span>
                            <span className="text-amber-800">
                              Min {run.counts.minor}
                            </span>
                            <span>Adv {run.counts.advisory}</span>
                          </div>
                          {run.status === "ready" ? (
                            <Button asChild size="sm" variant="outline" className="h-7">
                              <Link
                                to={`/runs/${run.id}/workbench`}
                                onClick={() => setActiveRunId(run.id)}
                              >
                                Open Workbench
                                <ArrowRight className="h-3 w-3" aria-hidden="true" />
                              </Link>
                            </Button>
                          ) : null}
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </CardContent>
          </Card>
        </div>

        {/* Right Column: Selected Run Intake, Upload & Processing */}
        <div className="space-y-6 lg:col-span-7">
          {!selectedRun ? (
            <EmptyState
              title="Select a run"
              description="Choose an existing run on the left or create a new run to upload DPR files."
            />
          ) : (
            <>
              {/* Processing Progress & Controls Card */}
              <Card>
                <CardHeader>
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <CardTitle>{selectedRun.name}</CardTitle>
                      <div className="font-mono text-[11px] text-muted-foreground">
                        {selectedRun.id}
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      <RunStatusChip status={selectedRun.status} />
                      <Button
                        size="sm"
                        disabled={
                          selectedRun.status === "processing" ||
                          (docsQuery.data?.length ?? 0) === 0 ||
                          processMutation.isPending
                        }
                        onClick={() => processMutation.mutate(selectedRun.id)}
                      >
                        {selectedRun.status === "processing" ||
                        processMutation.isPending ? (
                          <Loader2
                            className="h-3.5 w-3.5 animate-spin"
                            aria-hidden="true"
                          />
                        ) : (
                          <Play className="h-3.5 w-3.5" aria-hidden="true" />
                        )}
                        {selectedRun.status === "processing"
                          ? "Processing..."
                          : "Process Run"}
                      </Button>
                    </div>
                  </div>
                </CardHeader>
                <CardContent className="space-y-4">
                  {/* Pipeline stage tracker */}
                  <div className="space-y-2">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-medium text-foreground">
                        Pipeline Stage:{" "}
                        <span className="font-mono uppercase">
                          {selectedRun.progress.stage}
                        </span>
                      </span>
                      <span className="font-mono tabular-nums text-muted-foreground">
                        {selectedRun.progress.percent}%
                      </span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded bg-secondary">
                      <div
                        className={cn(
                          "h-full transition-all",
                          selectedRun.status === "failed"
                            ? "bg-red-600"
                            : selectedRun.status === "ready"
                              ? "bg-emerald-600"
                              : "bg-primary"
                        )}
                        style={{ width: `${selectedRun.progress.percent}%` }}
                      />
                    </div>
                    <div className="grid grid-cols-6 gap-1 pt-1">
                      {PIPELINE_STAGES.map((stage) => {
                        const active = selectedRun.progress.stage === stage;
                        const currentIdx = PIPELINE_STAGES.indexOf(
                          selectedRun.progress.stage
                        );
                        const stageIdx = PIPELINE_STAGES.indexOf(stage);
                        const completed =
                          selectedRun.status === "ready" || stageIdx < currentIdx;
                        return (
                          <div
                            key={stage}
                            className={cn(
                              "rounded border px-2 py-1 text-center font-mono text-[10px] uppercase",
                              active && selectedRun.status === "processing"
                                ? "border-primary bg-primary/10 font-semibold text-primary"
                                : completed
                                  ? "border-emerald-300 bg-emerald-50 text-emerald-900"
                                  : "border-border bg-secondary/40 text-muted-foreground"
                            )}
                          >
                            {stage}
                          </div>
                        );
                      })}
                    </div>
                  </div>

                  {selectedRun.warnings.length > 0 ? (
                    <div className="rounded border border-amber-300 bg-amber-50 p-3 text-xs text-amber-950">
                      <div className="font-semibold">Run Warnings</div>
                      <ul className="mt-1 list-disc pl-4 space-y-0.5">
                        {selectedRun.warnings.map((w, i) => (
                          <li key={i}>{w}</li>
                        ))}
                      </ul>
                    </div>
                  ) : null}

                  {selectedRun.error ? (
                    <div className="rounded border border-red-300 bg-red-50 p-3 text-xs text-red-900">
                      {selectedRun.error}
                    </div>
                  ) : null}
                </CardContent>
              </Card>

              {/* Multi-file Drag and Drop Upload */}
              <Card>
                <CardHeader>
                  <CardTitle>Upload DPR Pack Documents</CardTitle>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div
                    onDragOver={(e) => {
                      e.preventDefault();
                      setIsDragging(true);
                    }}
                    onDragLeave={() => setIsDragging(false)}
                    onDrop={(e) => {
                      e.preventDefault();
                      setIsDragging(false);
                      if (e.dataTransfer.files.length > 0) {
                        stageFiles(e.dataTransfer.files);
                      }
                    }}
                    className={cn(
                      "flex flex-col items-center justify-center rounded border-2 border-dashed p-6 text-center transition-colors",
                      isDragging
                        ? "border-primary bg-accent"
                        : "border-border bg-secondary/20"
                    )}
                  >
                    <UploadCloud
                      className="mb-2 h-7 w-7 text-muted-foreground"
                      aria-hidden="true"
                    />
                    <p className="text-xs font-medium text-foreground">
                      Drag and drop DPR files here (PDF, XLSX, DXF)
                    </p>
                    <p className="mt-0.5 text-[11px] text-muted-foreground">
                      Document kind is auto-detected from filename and can be overridden before upload.
                    </p>
                    <input
                      ref={fileInputRef}
                      type="file"
                      multiple
                      accept=".pdf,.xlsx,.xls,.dxf,.dwg"
                      className="hidden"
                      onChange={(e) => {
                        if (e.target.files && e.target.files.length > 0) {
                          stageFiles(e.target.files);
                          e.target.value = "";
                        }
                      }}
                    />
                    <Button
                      type="button"
                      variant="outline"
                      size="sm"
                      className="mt-3"
                      onClick={() => fileInputRef.current?.click()}
                    >
                      <FileUp className="h-3.5 w-3.5" aria-hidden="true" />
                      Browse Files
                    </Button>
                  </div>

                  {/* Staged files queue with kind override */}
                  {stagedFiles.length > 0 ? (
                    <div className="space-y-3">
                      <div className="overflow-hidden rounded border border-border">
                        <table className="w-full border-collapse text-left text-xs">
                          <thead>
                            <tr className="border-b border-border bg-secondary/50 text-[11px] font-semibold text-muted-foreground">
                              <th className="px-3 py-2">Queued File</th>
                              <th className="px-3 py-2">Size</th>
                              <th className="px-3 py-2">Document Kind</th>
                              <th className="w-12 px-3 py-2 text-right">Remove</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-border">
                            {stagedFiles.map((item) => (
                              <tr key={item.id}>
                                <td className="px-3 py-2 font-medium text-foreground">
                                  {item.file.name}
                                </td>
                                <td className="px-3 py-2 font-mono text-[11px] tabular-nums text-muted-foreground">
                                  {formatBytes(item.file.size)}
                                </td>
                                <td className="px-3 py-2">
                                  <select
                                    aria-label={`Kind for ${item.file.name}`}
                                    value={item.kind}
                                    onChange={(e) => {
                                      const nextKind = e.target.value as DocKind;
                                      setStagedFiles((prev) =>
                                        prev.map((f) =>
                                          f.id === item.id
                                            ? { ...f, kind: nextKind }
                                            : f
                                        )
                                      );
                                    }}
                                    className="h-7 rounded border border-input bg-card px-2 text-xs text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                                  >
                                    {DOC_KINDS.map((k) => (
                                      <option key={k} value={k}>
                                        {DOC_KIND_LABELS[k]}
                                      </option>
                                    ))}
                                  </select>
                                </td>
                                <td className="px-3 py-2 text-right">
                                  <Button
                                    type="button"
                                    variant="ghost"
                                    size="icon"
                                    className="h-7 w-7"
                                    aria-label={`Remove ${item.file.name}`}
                                    onClick={() =>
                                      setStagedFiles((prev) =>
                                        prev.filter((f) => f.id !== item.id)
                                      )
                                    }
                                  >
                                    <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                                  </Button>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>

                      <div className="flex justify-end gap-2">
                        <Button
                          type="button"
                          variant="ghost"
                          size="sm"
                          onClick={() => setStagedFiles([])}
                        >
                          Clear Queue
                        </Button>
                        <Button
                          type="button"
                          size="sm"
                          disabled={uploadMutation.isPending}
                          onClick={() =>
                            uploadMutation.mutate({
                              runId: selectedRun.id,
                              items: stagedFiles,
                            })
                          }
                        >
                          {uploadMutation.isPending
                            ? "Uploading..."
                            : `Upload ${stagedFiles.length} File(s)`}
                        </Button>
                      </div>
                    </div>
                  ) : null}

                  {/* Uploaded Documents Table */}
                  <div className="space-y-2 pt-2">
                    <h4 className="text-xs font-semibold text-foreground">
                      Uploaded Documents ({docsQuery.data?.length ?? 0})
                    </h4>
                    {docsQuery.isLoading ? (
                      <LoadingState label="Loading run documents..." rows={3} />
                    ) : docsQuery.isError ? (
                      <ErrorState
                        error={docsQuery.error}
                        onRetry={() => void docsQuery.refetch()}
                      />
                    ) : (docsQuery.data?.length ?? 0) === 0 ? (
                      <EmptyState
                        title="No documents uploaded yet"
                        description="Drop DPR reports, Schedule-B PDFs, BOQ spreadsheets, or CAD drawings above to attach them to this run."
                      />
                    ) : (
                      <div className="overflow-hidden rounded border border-border">
                        <table className="w-full border-collapse text-left text-xs">
                          <thead>
                            <tr className="border-b border-border bg-secondary/50 text-[11px] font-semibold text-muted-foreground">
                              <th className="px-3 py-2">Filename</th>
                              <th className="px-3 py-2">Kind</th>
                              <th className="px-3 py-2">Pages</th>
                              <th className="px-3 py-2">Size</th>
                              <th className="px-3 py-2">Status</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-border">
                            {(docsQuery.data ?? []).map((doc) => (
                              <tr key={doc.id}>
                                <td className="px-3 py-2">
                                  <div className="font-medium text-foreground">
                                    {doc.filename}
                                  </div>
                                  <div className="font-mono text-[10px] text-muted-foreground">
                                    {doc.id}
                                  </div>
                                </td>
                                <td className="px-3 py-2">
                                  <Badge variant="outline">
                                    {DOC_KIND_LABELS[doc.kind]}
                                  </Badge>
                                </td>
                                <td className="px-3 py-2 font-mono tabular-nums">
                                  {doc.page_count}
                                </td>
                                <td className="px-3 py-2 font-mono tabular-nums text-muted-foreground">
                                  {formatBytes(doc.size_bytes)}
                                </td>
                                <td className="px-3 py-2">
                                  <Badge
                                    variant={
                                      doc.status === "ready"
                                        ? "success"
                                        : doc.status === "failed"
                                          ? "danger"
                                          : "secondary"
                                    }
                                  >
                                    {doc.status}
                                  </Badge>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </div>
                </CardContent>
              </Card>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
