import { useCallback, useEffect, useMemo, useState } from "react";
import { useQueries, useQuery } from "@tanstack/react-query";
import { Panel, PanelGroup, PanelResizeHandle } from "react-resizable-panels";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { api } from "@/api/client";
import { ExportActions } from "@/components/ExportActions";
import { MockMarker } from "@/components/MockMarker";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { Button } from "@/components/ui/button";
import {
  ObservationDetail,
} from "@/components/workbench/ObservationDetail";
import {
  ObservationQueue,
  type QueueFilters,
} from "@/components/workbench/ObservationQueue";
import { PageViewer } from "@/components/workbench/PageViewer";
import { SEVERITY_ORDER, USE_MOCKS } from "@/lib/utils";
import { useAppContext } from "@/state/app-context";
import type { Action, Evidence, Observation } from "@/types/api";

export function WorkbenchPage() {
  const { runId: routeRunId } = useParams<{ runId?: string }>();
  const [searchParams, setSearchParams] = useSearchParams();
  const { activeRunId } = useAppContext();
  const runId = routeRunId ?? activeRunId;

  const [filters, setFilters] = useState<QueueFilters>({
    severity: "all",
    status: "all",
    category: "all",
  });
  const [selectedObsId, setSelectedObsId] = useState<string | null>(null);
  const [activeDocId, setActiveDocId] = useState<string | null>(null);
  const [activePage, setActivePage] = useState<number>(1);
  const [focusedEvidenceId, setFocusedEvidenceId] = useState<string | null>(null);
  const [requestedAction, setRequestedAction] = useState<{
    action: Action;
    nonce: number;
  } | null>(null);

  const runQuery = useQuery({
    queryKey: ["run", runId],
    queryFn: () => api.getRun(runId!),
    enabled: Boolean(runId),
  });

  const docsQuery = useQuery({
    queryKey: ["documents", runId],
    queryFn: () => api.listDocuments(runId!),
    enabled: Boolean(runId),
  });

  const obsQuery = useQuery({
    queryKey: ["observations", runId],
    queryFn: () => api.listObservations(runId!),
    enabled: Boolean(runId),
  });

  const documents = docsQuery.data ?? [];
  const observations = obsQuery.data ?? [];

  // Collect all unique evidence IDs across the run's observations for page-level highlight + dimming
  const uniqueEvidenceIds = useMemo(() => {
    const set = new Set<string>();
    for (const obs of observations) {
      for (const id of obs.evidence_ids) set.add(id);
      if (obs.expected) {
        for (const id of obs.expected.evidence_ids) set.add(id);
      }
      if (obs.found) {
        for (const id of obs.found.evidence_ids) set.add(id);
      }
    }
    const evParam = searchParams.get("ev");
    if (evParam) set.add(evParam);
    return Array.from(set);
  }, [observations, searchParams]);

  const evidenceQueries = useQueries({
    queries: uniqueEvidenceIds.map((evId) => ({
      queryKey: ["evidence", evId],
      queryFn: () => api.getEvidence(evId),
      staleTime: Infinity,
    })),
  });

  const evidenceById = useMemo(() => {
    const map: Record<string, Evidence> = {};
    for (const q of evidenceQueries) {
      if (q.data) {
        map[q.data.id] = q.data;
      }
    }
    return map;
  }, [evidenceQueries]);

  // Filter & order observations identically to the left queue (Critical -> Major -> Minor -> Advisory)
  const visibleObservations = useMemo(() => {
    const filtered = observations.filter((obs) => {
      if (filters.severity !== "all" && obs.severity !== filters.severity) {
        return false;
      }
      if (filters.status !== "all" && obs.status !== filters.status) {
        return false;
      }
      if (filters.category !== "all" && obs.category !== filters.category) {
        return false;
      }
      return true;
    });
    return SEVERITY_ORDER.flatMap((sev) =>
      filtered.filter((o) => o.severity === sev)
    );
  }, [observations, filters]);

  // Initialize selection or honour ?obs=... / ?ev=... jump from Reconciliation
  useEffect(() => {
    const evParam = searchParams.get("ev");
    const obsParam = searchParams.get("obs");
    const docParam = searchParams.get("doc");

    if (obsParam && observations.some((o) => o.id === obsParam)) {
      setSelectedObsId(obsParam);
    } else if (
      !selectedObsId &&
      visibleObservations.length > 0 &&
      visibleObservations[0]
    ) {
      setSelectedObsId(visibleObservations[0].id);
    }

    if (evParam && evidenceById[evParam]) {
      const ev = evidenceById[evParam];
      setActiveDocId(ev.document_id);
      setActivePage(ev.page);
      setFocusedEvidenceId(ev.id);
      const next = new URLSearchParams(searchParams);
      next.delete("ev");
      next.delete("doc");
      next.delete("obs");
      setSearchParams(next, { replace: true });
    } else if (docParam && documents.some((d) => d.id === docParam)) {
      setActiveDocId(docParam);
    }
  }, [
    observations,
    visibleObservations,
    selectedObsId,
    searchParams,
    setSearchParams,
    evidenceById,
    documents,
  ]);

  // Ensure default active document when documents arrive
  useEffect(() => {
    if (!activeDocId && documents.length > 0 && documents[0]) {
      setActiveDocId(documents[0].id);
      setActivePage(1);
    }
  }, [activeDocId, documents]);

  const selectedObs = useMemo(
    () =>
      visibleObservations.find((o) => o.id === selectedObsId) ??
      observations.find((o) => o.id === selectedObsId) ??
      null,
    [visibleObservations, observations, selectedObsId]
  );

  const jumpToEvidence = useCallback(
    (evidenceId: string) => {
      const ev = evidenceById[evidenceId];
      if (!ev) return;
      setActiveDocId(ev.document_id);
      setActivePage(ev.page);
      setFocusedEvidenceId(ev.id);
    },
    [evidenceById]
  );

  const handleSelectObservation = useCallback(
    (obs: Observation) => {
      setSelectedObsId(obs.id);
      const firstEvId = obs.evidence_ids[0];
      if (firstEvId && evidenceById[firstEvId]) {
        const ev = evidenceById[firstEvId];
        setActiveDocId(ev.document_id);
        setActivePage(ev.page);
        setFocusedEvidenceId(ev.id);
      } else {
        setFocusedEvidenceId(null);
      }
    },
    [evidenceById]
  );

  // When initial observation is auto-selected and its evidence finishes loading, sync viewer once
  useEffect(() => {
    if (selectedObs && !focusedEvidenceId && selectedObs.evidence_ids[0]) {
      const ev = evidenceById[selectedObs.evidence_ids[0]];
      if (ev) {
        setActiveDocId(ev.document_id);
        setActivePage(ev.page);
        setFocusedEvidenceId(ev.id);
      }
    }
  }, [selectedObs, focusedEvidenceId, evidenceById]);

  // Keyboard shortcuts: J/K move, A accept, R reject, O override
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const target = e.target as HTMLElement | null;
      const tag = target?.tagName?.toLowerCase();
      if (
        tag === "input" ||
        tag === "textarea" ||
        tag === "select" ||
        target?.isContentEditable
      ) {
        return;
      }
      if (e.metaKey || e.ctrlKey || e.altKey) return;

      const key = e.key.toLowerCase();
      if (key === "j" || key === "k") {
        if (visibleObservations.length === 0) return;
        e.preventDefault();
        const idx = visibleObservations.findIndex(
          (o) => o.id === selectedObsId
        );
        const nextIdx =
          key === "j"
            ? idx < visibleObservations.length - 1
              ? idx + 1
              : 0
            : idx > 0
              ? idx - 1
              : visibleObservations.length - 1;
        const targetObs = visibleObservations[nextIdx];
        if (targetObs) {
          handleSelectObservation(targetObs);
        }
        return;
      }

      if (key === "a" || key === "r" || key === "o") {
        if (!selectedObs) return;
        e.preventDefault();
        const action: Action =
          key === "a" ? "accept" : key === "r" ? "reject" : "override";
        setRequestedAction({ action, nonce: Date.now() });
      }
    };

    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [visibleObservations, selectedObsId, selectedObs, handleSelectObservation]);

  const pageEvidences = useMemo(() => {
    if (!activeDocId) return [];
    return Object.values(evidenceById).filter(
      (ev) => ev.document_id === activeDocId && ev.page === activePage
    );
  }, [evidenceById, activeDocId, activePage]);

  const selectedEvidenceIds = useMemo(() => {
    if (!selectedObs) return [];
    const ids = new Set<string>(selectedObs.evidence_ids);
    for (const id of selectedObs.expected?.evidence_ids ?? []) ids.add(id);
    for (const id of selectedObs.found?.evidence_ids ?? []) ids.add(id);
    return Array.from(ids);
  }, [selectedObs]);

  if (!runId) {
    return (
      <div className="p-6">
        <EmptyState
          title="No appraisal run selected"
          description="Create or select a DPR run from the Runs console before opening the Officer Workbench."
          action={
            <Button asChild>
              <Link to="/runs">Go to Runs</Link>
            </Button>
          }
        />
      </div>
    );
  }

  if (runQuery.isLoading || docsQuery.isLoading || obsQuery.isLoading) {
    return (
      <div className="p-6">
        <LoadingState label="Loading Officer Workbench..." rows={8} />
      </div>
    );
  }

  if (runQuery.isError || docsQuery.isError || obsQuery.isError) {
    return (
      <div className="p-6">
        <ErrorState
          error={runQuery.error ?? docsQuery.error ?? obsQuery.error}
          onRetry={() => {
            void runQuery.refetch();
            void docsQuery.refetch();
            void obsQuery.refetch();
          }}
          title="Failed to load workbench data"
        />
      </div>
    );
  }

  if (observations.length === 0) {
    return (
      <div className="p-6">
        <EmptyState
          title="No observations available for this run"
          description={
            runQuery.data?.status === "ready"
              ? "Processing finished with zero findings."
              : "Upload DPR documents and start processing in the Runs view to populate observations."
          }
          action={
            <Button asChild>
              <Link to="/runs">Open Runs & Upload</Link>
            </Button>
          }
        />
      </div>
    );
  }

  const run = runQuery.data;

  return (
    <div className="flex h-[calc(100vh-3rem)] flex-col overflow-hidden">
      {/* Workbench Sub-Header */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border bg-card px-4 py-2">
        <div className="flex flex-wrap items-center gap-3 text-xs">
          <span className="font-semibold text-foreground">
            Officer Workbench
          </span>
          <span className="font-mono text-[11px] text-muted-foreground">
            {run?.id}
          </span>
          <span className="text-muted-foreground">
            {documents.length} documents ·{" "}
            <span className="tabular-nums">{observations.length}</span> observations
          </span>
          {USE_MOCKS ? <MockMarker label="Mock Figures" /> : null}
        </div>
        <ExportActions runId={runId} compact />
      </div>

      {/* Three Resizable Panes */}
      <div className="min-h-0 flex-1">
        <PanelGroup direction="horizontal" autoSaveId="nhai-workbench-layout">
          <Panel defaultSize={25} minSize={18} maxSize={38}>
            <ObservationQueue
              observations={visibleObservations}
              selectedId={selectedObs?.id ?? null}
              onSelect={handleSelectObservation}
              filters={filters}
              onChangeFilters={setFilters}
            />
          </Panel>

          <PanelResizeHandle className="w-1.5 bg-border transition-colors hover:bg-primary/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring" />

          <Panel defaultSize={43} minSize={28}>
            <PageViewer
              documents={documents}
              activeDocId={activeDocId}
              activePage={activePage}
              onChangeDocument={(docId) => {
                setActiveDocId(docId);
                setActivePage(1);
              }}
              onChangePage={setActivePage}
              pageEvidences={pageEvidences}
              selectedEvidenceIds={selectedEvidenceIds}
              focusedEvidenceId={focusedEvidenceId}
              onFocusEvidence={setFocusedEvidenceId}
            />
          </Panel>

          <PanelResizeHandle className="w-1.5 bg-border transition-colors hover:bg-primary/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring" />

          <Panel defaultSize={32} minSize={24} maxSize={45}>
            <ObservationDetail
              observation={selectedObs}
              evidenceById={evidenceById}
              onJumpToEvidence={jumpToEvidence}
              requestedAction={requestedAction}
            />
          </Panel>
        </PanelGroup>
      </div>
    </div>
  );
}
