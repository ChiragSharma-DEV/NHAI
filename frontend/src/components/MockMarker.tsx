import { USE_MOCKS } from "@/lib/utils";

/**
 * Renders a clear, understated "[MOCK]" indicator whenever mock data is active
 * so officers never mistake sample figures for live backend metrics.
 */
export function MockMarker({
  label = "Mock",
  className = "",
}: {
  label?: string;
  className?: string;
}) {
  if (!USE_MOCKS) return null;
  return (
    <span
      className={`inline-flex items-center rounded border border-slate-300 bg-slate-100 px-1.5 py-0.5 font-mono text-[10px] font-medium uppercase tracking-wide text-slate-700 ${className}`}
      title="Simulated data served by MSW (VITE_USE_MOCKS=true)"
    >
      {label}
    </span>
  );
}
