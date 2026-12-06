import { AlertOctagon, Inbox, RefreshCw } from "lucide-react";
import { normalizeError } from "@/api/client";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import type { ApiErrorDetail } from "@/types/frontend";

export function LoadingState({
  label = "Loading data...",
  rows = 4,
}: {
  label?: string;
  rows?: number;
}) {
  return (
    <div
      className="space-y-3 rounded border border-border bg-card p-6"
      role="status"
      aria-live="polite"
    >
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium text-muted-foreground">{label}</span>
      </div>
      <div className="space-y-2">
        {Array.from({ length: rows }).map((_, i) => (
          <Skeleton key={i} className="h-7 w-full" />
        ))}
      </div>
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center rounded border border-dashed border-border bg-card px-6 py-12 text-center">
      <Inbox className="mb-3 h-7 w-7 text-muted-foreground" aria-hidden="true" />
      <h3 className="text-sm font-semibold text-foreground">{title}</h3>
      <p className="mt-1 max-w-md text-xs text-muted-foreground">{description}</p>
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  );
}

export function ErrorState({
  error,
  onRetry,
  title = "Unable to load resource",
}: {
  error: unknown;
  onRetry?: () => void;
  title?: string;
}) {
  const detail: ApiErrorDetail = normalizeError(error);
  return (
    <div
      className="rounded border border-red-300 bg-red-50 p-4 text-red-950"
      role="alert"
    >
      <div className="flex items-start gap-3">
        <AlertOctagon
          className="mt-0.5 h-4 w-4 shrink-0 text-red-700"
          aria-hidden="true"
        />
        <div className="min-w-0 flex-1 space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-xs font-semibold">{title}</span>
            <span className="rounded border border-red-300 bg-white px-1.5 py-0.5 font-mono text-[11px] font-medium text-red-800">
              {detail.code}
            </span>
          </div>
          <p className="text-xs text-red-900">{detail.message}</p>
          {detail.details ? (
            <pre className="mt-2 overflow-x-auto rounded border border-red-200 bg-white/80 p-2 font-mono text-[11px] text-red-900">
              {JSON.stringify(detail.details, null, 2)}
            </pre>
          ) : null}
          {onRetry ? (
            <div className="pt-2">
              <Button variant="outline" size="sm" onClick={onRetry}>
                <RefreshCw className="h-3.5 w-3.5" aria-hidden="true" />
                Retry
              </Button>
            </div>
          ) : null}
        </div>
      </div>
    </div>
  );
}
