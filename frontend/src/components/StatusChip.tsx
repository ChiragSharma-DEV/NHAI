import {
  CheckCircle2,
  Clock,
  FileCheck,
  Loader2,
  ShieldAlert,
  XCircle,
} from "lucide-react";
import { cn, RUN_STATUS_LABELS, STATUS_LABELS } from "@/lib/utils";
import type { ObsStatus, RunStatus } from "@/types/api";

export function RunStatusChip({ status }: { status: RunStatus }) {
  const map: Record<
    RunStatus,
    { className: string; icon: typeof CheckCircle2; spin?: boolean }
  > = {
    created: {
      className: "border-slate-300 bg-slate-100 text-slate-800",
      icon: Clock,
    },
    processing: {
      className: "border-blue-300 bg-blue-50 text-blue-900",
      icon: Loader2,
      spin: true,
    },
    ready: {
      className: "border-emerald-300 bg-emerald-50 text-emerald-900",
      icon: CheckCircle2,
    },
    failed: {
      className: "border-red-300 bg-red-50 text-red-900",
      icon: XCircle,
    },
  };
  const cfg = map[status];
  const Icon = cfg.icon;
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px] font-medium",
        cfg.className
      )}
    >
      <Icon
        className={cn("h-3 w-3 shrink-0", cfg.spin && "animate-spin")}
        aria-hidden="true"
      />
      <span>{RUN_STATUS_LABELS[status]}</span>
    </span>
  );
}

export function ObsStatusBadge({ status }: { status: ObsStatus }) {
  const map: Record<
    ObsStatus,
    { className: string; icon: typeof Clock }
  > = {
    open: {
      className: "border-slate-300 bg-slate-100 text-slate-800",
      icon: Clock,
    },
    accepted: {
      className: "border-emerald-300 bg-emerald-50 text-emerald-900",
      icon: CheckCircle2,
    },
    rejected: {
      className: "border-red-300 bg-red-50 text-red-900",
      icon: XCircle,
    },
    overridden: {
      className: "border-amber-300 bg-amber-50 text-amber-900",
      icon: ShieldAlert,
    },
    closed: {
      className: "border-slate-300 bg-slate-200 text-slate-800",
      icon: FileCheck,
    },
  };
  const cfg = map[status];
  const Icon = cfg.icon;
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded border px-1.5 py-0.5 text-[11px] font-medium",
        cfg.className
      )}
    >
      <Icon className="h-3 w-3 shrink-0" aria-hidden="true" />
      <span>{STATUS_LABELS[status]}</span>
    </span>
  );
}
