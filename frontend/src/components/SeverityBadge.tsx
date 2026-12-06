import {
  AlertCircle,
  AlertOctagon,
  AlertTriangle,
  Info,
  type LucideIcon,
} from "lucide-react";
import { cn, SEVERITY_LABELS } from "@/lib/utils";
import type { Severity } from "@/types/api";

interface SeverityMeta {
  icon: LucideIcon;
  label: string;
  badgeClass: string;
  stripeClass: string;
  textClass: string;
}

export const SEVERITY_META: Record<Severity, SeverityMeta> = {
  critical: {
    icon: AlertOctagon,
    label: SEVERITY_LABELS.critical,
    badgeClass: "border-red-300 bg-red-50 text-red-900",
    stripeClass: "bg-red-600",
    textClass: "text-red-800",
  },
  major: {
    icon: AlertTriangle,
    label: SEVERITY_LABELS.major,
    badgeClass: "border-orange-300 bg-orange-50 text-orange-900",
    stripeClass: "bg-orange-600",
    textClass: "text-orange-800",
  },
  minor: {
    icon: AlertCircle,
    label: SEVERITY_LABELS.minor,
    badgeClass: "border-amber-300 bg-amber-50 text-amber-900",
    stripeClass: "bg-amber-600",
    textClass: "text-amber-800",
  },
  advisory: {
    icon: Info,
    label: SEVERITY_LABELS.advisory,
    badgeClass: "border-slate-300 bg-slate-100 text-slate-800",
    stripeClass: "bg-slate-600",
    textClass: "text-slate-700",
  },
};

export function SeverityBadge({
  severity,
  compact = false,
  className,
}: {
  severity: Severity;
  compact?: boolean;
  className?: string;
}) {
  const meta = SEVERITY_META[severity];
  const Icon = meta.icon;
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded border font-medium leading-none",
        compact ? "px-1.5 py-0.5 text-[11px]" : "px-2 py-1 text-xs",
        meta.badgeClass,
        className
      )}
    >
      <Icon className={compact ? "h-3 w-3 shrink-0" : "h-3.5 w-3.5 shrink-0"} aria-hidden="true" />
      <span>{meta.label}</span>
    </span>
  );
}
