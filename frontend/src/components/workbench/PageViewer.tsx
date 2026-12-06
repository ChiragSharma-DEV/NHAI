import { useEffect, useMemo, useRef, useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  Eye,
  EyeOff,
  FileText,
  Maximize2,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import { api } from "@/api/client";
import { Button } from "@/components/ui/button";
import {
  clampZoom,
  computeFitWidthZoom,
  scaleNormalizedBbox,
  ZOOM_STEP,
} from "@/lib/bbox";
import { DOC_KIND_LABELS } from "@/lib/utils";
import type { Document, Evidence } from "@/types/api";

interface PageViewerProps {
  documents: Document[];
  activeDocId: string | null;
  activePage: number;
  onChangeDocument: (docId: string) => void;
  onChangePage: (pageNo: number) => void;
  pageEvidences: Evidence[];
  selectedEvidenceIds: string[];
  focusedEvidenceId: string | null;
  onFocusEvidence: (evidenceId: string) => void;
}

export function PageViewer({
  documents,
  activeDocId,
  activePage,
  onChangeDocument,
  onChangePage,
  pageEvidences,
  selectedEvidenceIds,
  focusedEvidenceId,
  onFocusEvidence,
}: PageViewerProps) {
  const scrollContainerRef = useRef<HTMLDivElement | null>(null);
  const [zoom, setZoom] = useState<number>(0.75);
  const [fitWidthMode, setFitWidthMode] = useState<boolean>(true);
  const [showOtherBoxes, setShowOtherBoxes] = useState<boolean>(true);
  const [imgStatus, setImgStatus] = useState<"loading" | "loaded" | "error">(
    "loading"
  );
  const [naturalSize, setNaturalSize] = useState<{
    width: number;
    height: number;
  } | null>(null);

  const activeDoc = useMemo(
    () => documents.find((d) => d.id === activeDocId) ?? documents[0] ?? null,
    [documents, activeDocId]
  );

  const pageMeta = activeDoc?.pages.find((p) => p.no === activePage);
  const baseWidth = pageMeta?.width_px ?? naturalSize?.width ?? 1240;
  const baseHeight = pageMeta?.height_px ?? naturalSize?.height ?? 1754;

  const renderedWidth = Math.round(baseWidth * zoom);
  const renderedHeight = Math.round(baseHeight * zoom);

  // Recalculate fit-width zoom when container resizes or document page width changes
  useEffect(() => {
    if (!fitWidthMode || !scrollContainerRef.current) return;
    const el = scrollContainerRef.current;

    const updateFit = () => {
      const w = el.clientWidth;
      if (w > 0) {
        setZoom(computeFitWidthZoom(w, baseWidth, 32));
      }
    };

    updateFit();
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(updateFit);
    observer.observe(el);
    return () => observer.disconnect();
  }, [fitWidthMode, baseWidth, activeDoc?.id, activePage]);

  const imgUrl = activeDoc
    ? api.getPageImageUrl(activeDoc.id, activePage)
    : null;

  useEffect(() => {
    if (imgUrl) {
      setImgStatus("loading");
    }
  }, [imgUrl]);

  const selectedSet = useMemo(
    () => new Set(selectedEvidenceIds),
    [selectedEvidenceIds]
  );

  // Sort boxes so dimmed ones draw underneath highlighted ones
  const sortedEvidences = useMemo(() => {
    return [...pageEvidences].sort((a, b) => {
      const aSelected = selectedSet.has(a.id) ? 1 : 0;
      const bSelected = selectedSet.has(b.id) ? 1 : 0;
      if (aSelected !== bSelected) return aSelected - bSelected;
      const aFocused = a.id === focusedEvidenceId ? 1 : 0;
      const bFocused = b.id === focusedEvidenceId ? 1 : 0;
      return aFocused - bFocused;
    });
  }, [pageEvidences, selectedSet, focusedEvidenceId]);

  const inspectedEvidence = useMemo(() => {
    if (focusedEvidenceId) {
      const match = pageEvidences.find((e) => e.id === focusedEvidenceId);
      if (match) return match;
    }
    return pageEvidences.find((e) => selectedSet.has(e.id)) ?? null;
  }, [pageEvidences, focusedEvidenceId, selectedSet]);

  if (!activeDoc) {
    return (
      <div className="flex h-full items-center justify-center bg-muted/40 p-6 text-xs text-muted-foreground">
        No documents uploaded for this run.
      </div>
    );
  }

  const maxPage = Math.max(1, activeDoc.page_count || activeDoc.pages.length || 1);

  return (
    <div className="flex h-full flex-col bg-slate-100">
      {/* Viewer Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border bg-card px-3 py-2">
        {/* Document & Page Controls */}
        <div className="flex min-w-0 items-center gap-2">
          <FileText
            className="h-3.5 w-3.5 shrink-0 text-muted-foreground"
            aria-hidden="true"
          />
          <label htmlFor="viewer-doc-select" className="sr-only">
            Document
          </label>
          <select
            id="viewer-doc-select"
            value={activeDoc.id}
            onChange={(e) => onChangeDocument(e.target.value)}
            className="h-7 max-w-[220px] truncate rounded border border-border bg-card px-2 text-xs font-medium text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            {documents.map((doc) => (
              <option key={doc.id} value={doc.id}>
                {doc.filename} ({DOC_KIND_LABELS[doc.kind]})
              </option>
            ))}
          </select>

          <div className="flex items-center gap-1 border-l border-border pl-2">
            <Button
              variant="outline"
              size="icon"
              className="h-7 w-7"
              disabled={activePage <= 1}
              onClick={() => onChangePage(Math.max(1, activePage - 1))}
              aria-label="Previous page"
            >
              <ChevronLeft className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
            <span className="min-w-[68px] text-center font-mono text-[11px] font-medium tabular-nums text-foreground">
              Page {activePage} / {maxPage}
            </span>
            <Button
              variant="outline"
              size="icon"
              className="h-7 w-7"
              disabled={activePage >= maxPage}
              onClick={() => onChangePage(Math.min(maxPage, activePage + 1))}
              aria-label="Next page"
            >
              <ChevronRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
          </div>
        </div>

        {/* Zoom & Overlay Controls */}
        <div className="flex items-center gap-1.5">
          <Button
            variant="outline"
            size="sm"
            className="h-7 px-2 text-[11px]"
            onClick={() => setShowOtherBoxes((v) => !v)}
            title="Toggle dimmed bounding boxes from other observations"
          >
            {showOtherBoxes ? (
              <Eye className="h-3.5 w-3.5" aria-hidden="true" />
            ) : (
              <EyeOff className="h-3.5 w-3.5" aria-hidden="true" />
            )}
            <span>{showOtherBoxes ? "Other boxes on" : "Other boxes off"}</span>
          </Button>

          <div className="flex items-center gap-1 border-l border-border pl-2">
            <Button
              variant="outline"
              size="icon"
              className="h-7 w-7"
              onClick={() => {
                setFitWidthMode(false);
                setZoom((z) => clampZoom(z - ZOOM_STEP));
              }}
              aria-label="Zoom out"
            >
              <ZoomOut className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
            <span className="min-w-[46px] text-center font-mono text-[11px] font-medium tabular-nums text-foreground">
              {Math.round(zoom * 100)}%
            </span>
            <Button
              variant="outline"
              size="icon"
              className="h-7 w-7"
              onClick={() => {
                setFitWidthMode(false);
                setZoom((z) => clampZoom(z + ZOOM_STEP));
              }}
              aria-label="Zoom in"
            >
              <ZoomIn className="h-3.5 w-3.5" aria-hidden="true" />
            </Button>
            <Button
              variant={fitWidthMode ? "secondary" : "outline"}
              size="sm"
              className="h-7 px-2 text-[11px]"
              onClick={() => {
                setFitWidthMode(true);
                if (scrollContainerRef.current) {
                  setZoom(
                    computeFitWidthZoom(
                      scrollContainerRef.current.clientWidth,
                      baseWidth,
                      32
                    )
                  );
                }
              }}
            >
              <Maximize2 className="h-3 w-3" aria-hidden="true" />
              Fit Width
            </Button>
          </div>
        </div>
      </div>

      {/* Scrollable Page Canvas + SVG Bounding Box Overlay */}
      <div
        ref={scrollContainerRef}
        className="relative flex-1 overflow-auto p-4"
      >
        <div
          className="relative mx-auto border border-slate-300 bg-white shadow-sm"
          style={{
            width: `${renderedWidth}px`,
            height: `${renderedHeight}px`,
          }}
        >
          {imgUrl ? (
            <img
              src={imgUrl}
              alt={`${activeDoc.filename} page ${activePage}`}
              width={renderedWidth}
              height={renderedHeight}
              onLoad={(e) => {
                const img = e.currentTarget;
                if (img.naturalWidth > 0 && img.naturalHeight > 0) {
                  setNaturalSize({
                    width: img.naturalWidth,
                    height: img.naturalHeight,
                  });
                }
                setImgStatus("loaded");
              }}
              onError={() => setImgStatus("error")}
              className="block h-full w-full select-none object-contain"
              draggable={false}
            />
          ) : null}

          {imgStatus === "loading" ? (
            <div className="absolute inset-0 flex items-center justify-center bg-white/80 text-xs text-muted-foreground">
              Rendering page {activePage}...
            </div>
          ) : null}

          {imgStatus === "error" ? (
            <div className="absolute inset-0 flex flex-col items-center justify-center gap-1 bg-slate-50 p-4 text-center text-xs text-muted-foreground">
              <span className="font-medium text-foreground">
                Page image unavailable
              </span>
              <span className="font-mono text-[11px]">
                {imgUrl}
              </span>
            </div>
          ) : null}

          {/* Normalised Bounding Box SVG Overlay */}
          <svg
            width={renderedWidth}
            height={renderedHeight}
            viewBox={`0 0 ${renderedWidth} ${renderedHeight}`}
            className="pointer-events-none absolute inset-0 h-full w-full"
            aria-label="Evidence bounding box overlay"
          >
            {sortedEvidences.map((ev) => {
              if (!ev.bbox) return null;
              const isSelected = selectedSet.has(ev.id);
              const isFocused = ev.id === focusedEvidenceId;
              if (!isSelected && !showOtherBoxes) return null;

              const rect = scaleNormalizedBbox(
                ev.bbox,
                renderedWidth,
                renderedHeight
              );
              if (rect.width <= 0 || rect.height <= 0) return null;

              return (
                <g
                  key={ev.id}
                  className="pointer-events-auto cursor-pointer"
                  onClick={() => onFocusEvidence(ev.id)}
                >
                  <rect
                    x={rect.x}
                    y={rect.y}
                    width={rect.width}
                    height={rect.height}
                    rx={2}
                    data-evidence-id={ev.id}
                    data-highlighted={isSelected ? "true" : "false"}
                    fill={
                      isFocused
                        ? "rgba(29, 78, 216, 0.20)"
                        : isSelected
                          ? "rgba(29, 78, 216, 0.12)"
                          : "rgba(100, 116, 139, 0.06)"
                    }
                    stroke={
                      isFocused
                        ? "#1E40AF"
                        : isSelected
                          ? "#1D4ED8"
                          : "#64748B"
                    }
                    strokeWidth={isFocused ? 3 : isSelected ? 2.25 : 1}
                    strokeDasharray={isSelected ? undefined : "4 3"}
                    opacity={isSelected ? 1 : 0.35}
                  />
                  {isSelected ? (
                    <g>
                      <rect
                        x={rect.x}
                        y={Math.max(0, rect.y - 18)}
                        width={Math.min(180, Math.max(90, ev.id.length * 6.5))}
                        height={18}
                        rx={2}
                        fill={isFocused ? "#1E40AF" : "#1D4ED8"}
                      />
                      <text
                        x={rect.x + 5}
                        y={Math.max(12, rect.y - 5)}
                        fill="#FFFFFF"
                        fontSize="10"
                        fontFamily="IBM Plex Mono, monospace"
                        fontWeight="600"
                      >
                        {ev.id.replace(/^EV-DOC-[a-z0-9]+-/i, "EV-")}
                      </text>
                    </g>
                  ) : null}
                </g>
              );
            })}
          </svg>
        </div>
      </div>

      {/* Bottom Evidence Citation Strip (critical for table/xlsx/non-spatial citations) */}
      <div className="border-t border-border bg-card px-3 py-2">
        {inspectedEvidence ? (
          <div className="flex flex-wrap items-start justify-between gap-2 text-xs">
            <div className="min-w-0 flex-1 space-y-0.5">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono text-[11px] font-semibold text-primary">
                  {inspectedEvidence.id}
                </span>
                <span className="rounded border border-border bg-secondary px-1.5 py-0.5 font-mono text-[10px] uppercase text-foreground">
                  {inspectedEvidence.source}
                </span>
                {inspectedEvidence.table_id ? (
                  <span className="font-mono text-[11px] text-muted-foreground">
                    Table: {inspectedEvidence.table_id}
                    {inspectedEvidence.row !== null
                      ? ` · Row ${inspectedEvidence.row + 1}`
                      : ""}
                  </span>
                ) : null}
                {!inspectedEvidence.bbox ? (
                  <span className="text-[11px] italic text-muted-foreground">
                    No spatial bounding box (tabular/index citation)
                  </span>
                ) : null}
              </div>
              <p className="truncate font-mono text-[11px] text-foreground" title={inspectedEvidence.raw_text}>
                {inspectedEvidence.raw_text}
              </p>
            </div>
          </div>
        ) : (
          <div className="text-[11px] text-muted-foreground">
            Select an observation or click a bounding box on the page to inspect extracted citation text.
          </div>
        )}
      </div>
    </div>
  );
}
