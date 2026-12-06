import { cn } from "@/lib/utils";

export function Skeleton({ className }: { className?: string }) {
  return (
    <div
      className={cn("rounded bg-slate-200/80", className)}
      aria-hidden="true"
    />
  );
}
