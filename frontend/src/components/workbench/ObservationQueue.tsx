import { useEffect, useRef } from "react";
import { Filter, History, Keyboard } from "lucide-react";
import { MockMarker } from "@/components/MockMarker";
import { SEVERITY_META, SeverityBadge } from "@/components/SeverityBadge";
import { ObsStatusBadge } from "@/components/StatusChip";
import { Button } from "@/components/ui/button";
import {
  CATEGORY_LABELS,
  cn,
  SEVERITY_LABELS,
  SEVERITY_ORDER,
  STATUS_LABELS,
  USE_MOCKS,
} from "@/lib/utils";
import type { Category, Observation, ObsStatus, Severity } from "@/types/api";

export interface QueueFilters {
  severity: Severity | "all";
  status: ObsStatus | "all";
  category: Category | "all";
}

interface ObservationQueueProps {
  observations: Observation[];
  selectedId: string | null;
  onSelect: (obs: Observation) => void;
  filters: QueueFilters;
  onChangeFilters: (next: QueueFilters) => void;
}

const STATUS_OPTIONS: Array<ObsStatus | "all"> = [
  "all",
  "open",
  "accepted",
  "rejected",
  "overridden",
  "closed",
];

const CATEGORY_OPTIONS: Array<Category | "all"> = [
  "all",
  "cross_document",
  "arithmetic",
  "technical",
  "completeness",
  "code_reference",
];

export function ObservationQueue({
  observations,
  selectedId,
  onSelect,
  filters,
  onChangeFilters,
}: ObservationQueueProps) {
  const itemRefs = useRef<Record<string, HTMLButtonElement | null>>({});

  useEffect(() => {
    if (selectedId && itemRefs.current[selectedId]) {
      itemRefs.current[selectedId]?.scrollIntoView({
        block: "nearest",
      });
    }
  }, [selectedId]);

  const grouped = SEVERITY_ORDER.map((sev) => ({
    severity: sev,
    items: observations.filter((o) => o.severity === sev),
  })).filter((g) => g.items.length > 0);

  const hasActiveFilters =
    filters.severity !== "all" ||
    filters.status !== "all" ||
    filters.category !== "all";

  return (
    <div className="flex h-full flex-col bg-card">
      {/* Queue Header & Filters */}
      <div className="space-y-2 border-b border-border bg-secondary/40 p-3">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-1.5">
            <Filter className="h-3.5 w-3.5 text-muted-foreground" aria-hidden="true" />
            <h2 className="text-xs font-semibold uppercase tracking-wide text-foreground">
              Observations
            </h2>
            <span className="rounded bg-secondary px-1.5 py-0.5 font-mono text-[11px] font-semibold tabular-nums text-foreground">
              {observations.length}
            </span>
            {USE_MOCKS ? <MockMarker /> : null}
          </div>
          {hasActiveFilters ? (
            <Button
              variant="ghost"
              size="sm"
              className="h-6 px-2 text-[11px]"
              onClick={() =>
                onChangeFilters({
                  severity: "all",
                  status: "all",
                  category: "all",
                })
              }
            >
              Clear filters
            </Button>
          ) : null}
        </div>

        {/* Severity Chips */}
        <div className="space-y-1">
          <div className="text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
            Severity
          </div>
          <div className="flex flex-wrap gap-1" role="group" aria-label="Filter by severity">
            <button
              type="button"
              onClick={() => onChangeFilters({ ...filters, severity: "all" })}
              className={cn(
                "rounded border px-2 py-0.5 text-[11px] font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                filters.severity === "all"
                  ? "border-primary bg-primary text-primary-foreground"
                  : "border-border bg-card text-foreground hover:bg-secondary"
              )}
            >
              All
            </button>
            {SEVERITY_ORDER.map((sev) => {
              const meta = SEVERITY_META[sev];
              const Icon = meta.icon;
              const active = filters.severity === sev;
              return (
                <button
                  key={sev}
                  type="button"
                  onClick={() =>
                    onChangeFilters({
                      ...filters,
                      severity: active ? "all" : sev,
                    })
                  }
                  className={cn(
                    "inline-flex items-center gap-1 rounded border px-1.5 py-0.5 text-[11px] font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                    active
                      ? "border-primary bg-primary text-primary-foreground"
                      : "border-border bg-card text-foreground hover:bg-secondary"
                  )}
                >
                  <Icon className="h-3 w-3" aria-hidden="true" />
                  <span>{SEVERITY_LABELS[sev]}</span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Status Chips */}
        <div className="space-y-1">
          <div className="text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
            Status
          </div>
          <div className="flex flex-wrap gap-1" role="group" aria-label="Filter by status">
            {STATUS_OPTIONS.map((st) => {
              const active = filters.status === st;
              return (
                <button
                  key={st}
                  type="button"
                  onClick={() =>
                    onChangeFilters({
                      ...filters,
                      status: st === "all" ? "all" : active ? "all" : st,
                    })
                  }
                  className={cn(
                    "rounded border px-1.5 py-0.5 text-[11px] font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                    active
                      ? "border-primary bg-primary text-primary-foreground"
                      : "border-border bg-card text-foreground hover:bg-secondary"
                  )}
                >
                  {st === "all" ? "All" : STATUS_LABELS[st]}
                </button>
              );
            })}
          </div>
        </div>

        {/* Category Chips */}
        <div className="space-y-1">
          <div className="text-[10px] font-medium uppercase tracking-wide text-muted-foreground">
            Category
          </div>
          <div className="flex flex-wrap gap-1" role="group" aria-label="Filter by category">
            {CATEGORY_OPTIONS.map((cat) => {
              const active = filters.category === cat;
              return (
                <button
                  key={cat}
                  type="button"
                  onClick={() =>
                    onChangeFilters({
                      ...filters,
                      category: cat === "all" ? "all" : active ? "all" : cat,
                    })
                  }
                  className={cn(
                    "rounded border px-1.5 py-0.5 text-[11px] font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                    active
                      ? "border-primary bg-primary text-primary-foreground"
                      : "border-border bg-card text-foreground hover:bg-secondary"
                  )}
                >
                  {cat === "all" ? "All" : CATEGORY_LABELS[cat]}
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* Grouped Observation List */}
      <div className="flex-1 overflow-y-auto" role="listbox" aria-label="Observations list">
        {grouped.length === 0 ? (
          <div className="p-6 text-center text-xs text-muted-foreground">
            No observations match the selected filters.
          </div>
        ) : (
          grouped.map((group) => {
            const meta = SEVERITY_META[group.severity];
            const Icon = meta.icon;
            return (
              <div key={group.severity} className="border-b border-border last:border-b-0">
                <div className="sticky top-0 z-10 flex items-center justify-between border-b border-border bg-secondary px-3 py-1.5">
                  <div className="flex items-center gap-1.5">
                    <Icon
                      className={cn("h-3.5 w-3.5", meta.textClass)}
                      aria-hidden="true"
                    />
                    <span className="text-xs font-semibold text-foreground">
                      {meta.label}
                    </span>
                  </div>
                  <span className="rounded bg-card px-1.5 py-0.5 font-mono text-[11px] font-semibold tabular-nums text-foreground">
                    {group.items.length}
                  </span>
                </div>

                <div className="divide-y divide-border">
                  {group.items.map((obs) => {
                    const isSelected = obs.id === selectedId;
                    return (
                      <button
                        key={obs.id}
                        ref={(el) => {
                          itemRefs.current[obs.id] = el;
                        }}
                        type="button"
                        role="option"
                        aria-selected={isSelected}
                        onClick={() => onSelect(obs)}
                        className={cn(
                          "relative flex w-full flex-col gap-1.5 px-3 py-2.5 text-left transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring",
                          isSelected
                            ? "bg-accent"
                            : "bg-card hover:bg-secondary/50"
                        )}
                      >
                        {/* Left severity stripe */}
                        <span
                          className={cn(
                            "absolute inset-y-0 left-0 w-1",
                            meta.stripeClass
                          )}
                          aria-hidden="true"
                        />
                        <div className="flex items-center justify-between gap-2 pl-1">
                          <span className="font-mono text-[11px] font-medium text-muted-foreground">
                            {obs.rule_id}
                          </span>
                          <div className="flex items-center gap-1">
                            {obs.precedent_count > 0 ? (
                              <span
                                className="inline-flex items-center gap-0.5 rounded border border-blue-200 bg-blue-50 px-1 py-0.5 font-mono text-[10px] font-medium text-blue-800"
                                title={`${obs.precedent_count} prior precedent(s)`}
                              >
                                <History className="h-2.5 w-2.5" aria-hidden="true" />
                                {obs.precedent_count}
                              </span>
                            ) : null}
                            <ObsStatusBadge status={obs.status} />
                          </div>
                        </div>

                        <div className="pl-1 text-xs font-medium leading-snug text-foreground line-clamp-2">
                          {obs.title}
                        </div>

                        <div className="flex items-center justify-between gap-2 pl-1 text-[11px] text-muted-foreground">
                          <SeverityBadge severity={obs.severity} compact />
                          <span className="truncate">
                            {obs.context.structure_id ?? CATEGORY_LABELS[obs.category]}
                          </span>
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>
            );
          })
        )}
      </div>

      {/* Keyboard shortcut legend */}
      <div className="flex items-center justify-between border-t border-border bg-secondary/40 px-3 py-1.5 text-[11px] text-muted-foreground">
        <span className="inline-flex items-center gap-1">
          <Keyboard className="h-3 w-3" aria-hidden="true" />
          Shortcuts:
        </span>
        <span className="font-mono text-[10px]">
          J/K Move · A Accept · R Reject · O Override
        </span>
      </div>
    </div>
  );
}
