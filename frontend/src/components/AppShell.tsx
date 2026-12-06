import { useEffect } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  CheckSquare,
  Download,
  FolderKanban,
  GitCompare,
  Landmark,
  ShieldCheck,
  Table2,
  UserCheck,
} from "lucide-react";
import { NavLink, Outlet, useParams } from "react-router-dom";
import { api } from "@/api/client";
import { MockMarker } from "@/components/MockMarker";
import { RunStatusChip } from "@/components/StatusChip";
import { cn, ROLE_LABELS, USE_MOCKS } from "@/lib/utils";
import { useAppContext } from "@/state/app-context";
import type { Role } from "@/types/api";

export function AppShell() {
  const { runId: routeRunId } = useParams<{ runId?: string }>();
  const { actingRole, setActingRole, activeRunId, setActiveRunId } =
    useAppContext();

  const runsQuery = useQuery({
    queryKey: ["runs"],
    queryFn: api.listRuns,
    staleTime: 15_000,
  });

  const runs = runsQuery.data ?? [];

  // Keep activeRunId synchronized with route param or default to first run
  useEffect(() => {
    if (routeRunId && routeRunId !== activeRunId) {
      setActiveRunId(routeRunId);
      return;
    }
    if (!activeRunId && runs.length > 0 && runs[0]) {
      setActiveRunId(runs[0].id);
    }
  }, [routeRunId, activeRunId, runs, setActiveRunId]);

  const effectiveRunId = routeRunId ?? activeRunId ?? runs[0]?.id ?? null;
  const activeRun = runs.find((r) => r.id === effectiveRunId) ?? null;

  const navItems = [
    { to: "/runs", label: "Runs", icon: FolderKanban },
    {
      to: effectiveRunId ? `/runs/${effectiveRunId}/workbench` : "/workbench",
      label: "Workbench",
      icon: CheckSquare,
    },
    {
      to: effectiveRunId
        ? `/runs/${effectiveRunId}/reconciliation`
        : "/reconciliation",
      label: "Reconciliation",
      icon: GitCompare,
    },
    {
      to: effectiveRunId ? `/runs/${effectiveRunId}/coverage` : "/coverage",
      label: "Coverage",
      icon: Table2,
    },
    { to: "/audit", label: "Audit", icon: ShieldCheck },
    {
      to: effectiveRunId ? `/runs/${effectiveRunId}/export` : "/export",
      label: "Export",
      icon: Download,
    },
  ];

  return (
    <div className="flex min-h-screen flex-col bg-background text-foreground">
      <header className="sticky top-0 z-30 border-b border-border bg-card">
        <div className="flex h-12 items-center justify-between gap-4 px-4">
          {/* Left: Authority Mark + Active Run + Status */}
          <div className="flex min-w-0 items-center gap-3">
            <div className="flex items-center gap-2 border-r border-border pr-3">
              <div className="flex h-7 w-7 items-center justify-center rounded bg-primary text-primary-foreground">
                <Landmark className="h-4 w-4" aria-hidden="true" />
              </div>
              <div className="leading-tight">
                <div className="text-xs font-semibold tracking-tight text-foreground">
                  NHAI DPR Review
                </div>
                <div className="text-[10px] font-medium text-muted-foreground">
                  Technical Appraisal Workbench
                </div>
              </div>
            </div>

            {activeRun ? (
              <div className="flex min-w-0 items-center gap-2">
                <label htmlFor="active-run-select" className="sr-only">
                  Active Appraisal Run
                </label>
                <select
                  id="active-run-select"
                  value={activeRun.id}
                  onChange={(e) => setActiveRunId(e.target.value)}
                  className="h-7 max-w-[260px] truncate rounded border border-border bg-secondary/50 px-2 text-xs font-medium text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  title={`${activeRun.name} (${activeRun.id})`}
                >
                  {runs.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.name}
                    </option>
                  ))}
                </select>
                <RunStatusChip status={activeRun.status} />
                {USE_MOCKS ? <MockMarker label="Mock Run" /> : null}
              </div>
            ) : (
              <span className="text-xs text-muted-foreground">
                {runsQuery.isLoading ? "Loading runs..." : "No run selected"}
              </span>
            )}
          </div>

          {/* Center: Primary Navigation */}
          <nav
            aria-label="Primary workbench navigation"
            className="flex items-center gap-1"
          >
            {navItems.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.label}
                  to={item.to}
                  className={({ isActive }) =>
                    cn(
                      "inline-flex h-8 items-center gap-1.5 rounded px-2.5 text-xs font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                      isActive
                        ? "bg-primary/10 text-primary"
                        : "text-muted-foreground hover:bg-secondary hover:text-foreground"
                    )
                  }
                >
                  <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                  <span>{item.label}</span>
                </NavLink>
              );
            })}
          </nav>

          {/* Right: Acting As Role Selector */}
          <div className="flex items-center gap-2 border-l border-border pl-3">
            <UserCheck
              className="h-3.5 w-3.5 shrink-0 text-muted-foreground"
              aria-hidden="true"
            />
            <label
              htmlFor="acting-role-select"
              className="text-xs font-medium text-muted-foreground whitespace-nowrap"
            >
              Acting as
            </label>
            <select
              id="acting-role-select"
              value={actingRole}
              onChange={(e) => setActingRole(e.target.value as Role)}
              className={cn(
                "h-7 rounded border px-2 text-xs font-semibold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                actingRole === "approver"
                  ? "border-primary/40 bg-primary/10 text-primary"
                  : "border-border bg-card text-foreground"
              )}
            >
              {(Object.keys(ROLE_LABELS) as Role[]).map((role) => (
                <option key={role} value={role}>
                  {ROLE_LABELS[role]}
                </option>
              ))}
            </select>
          </div>
        </div>
      </header>

      <main className="flex flex-1 flex-col">
        <Outlet />
      </main>
    </div>
  );
}
