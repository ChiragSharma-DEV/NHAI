import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, RefreshCw, ShieldAlert, ShieldCheck } from "lucide-react";
import { api, normalizeError } from "@/api/client";
import { MockMarker } from "@/components/MockMarker";
import { EmptyState, ErrorState, LoadingState } from "@/components/StateViews";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  cn,
  formatDateTime,
  ROLE_LABELS,
  truncateHash,
  USE_MOCKS,
} from "@/lib/utils";
import type { Role } from "@/types/api";
import type { ApiErrorDetail, AuditResponse } from "@/types/frontend";

export function AuditPage() {
  const queryClient = useQueryClient();
  const [lastVerifiedAt, setLastVerifiedAt] = useState<string | null>(null);
  const [verifyError, setVerifyError] = useState<ApiErrorDetail | null>(null);

  const auditQuery = useQuery({
    queryKey: ["audit"],
    queryFn: api.getAudit,
  });

  const verifyMutation = useMutation({
    mutationFn: api.verifyAudit,
    onSuccess: (res: AuditResponse) => {
      setVerifyError(null);
      setLastVerifiedAt(new Date().toISOString());
      queryClient.setQueryData(["audit"], res);
    },
    onError: (err) => {
      setVerifyError(normalizeError(err));
    },
  });

  if (auditQuery.isLoading) {
    return (
      <div className="p-6">
        <LoadingState label="Loading tamper-evident audit ledger..." rows={6} />
      </div>
    );
  }

  if (auditQuery.isError) {
    return (
      <div className="p-6">
        <ErrorState
          error={auditQuery.error}
          onRetry={() => void auditQuery.refetch()}
          title="Failed to load audit ledger"
        />
      </div>
    );
  }

  const data = auditQuery.data;
  const entries = data?.entries ?? [];
  const chainValid = data?.chain_valid ?? false;
  const firstBrokenSeq = data?.first_broken_seq ?? null;

  return (
    <div className="mx-auto w-full max-w-[1440px] space-y-6 p-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-lg font-semibold text-foreground">
              Tamper-Evident Audit Ledger
            </h1>
            {USE_MOCKS ? <MockMarker /> : null}
          </div>
          <p className="text-xs text-muted-foreground">
            Append-only cryptographic hash chain recording run creation, uploads, processing stages, and every officer decision.
          </p>
        </div>

        <Button
          onClick={() => verifyMutation.mutate()}
          disabled={verifyMutation.isPending}
        >
          {verifyMutation.isPending ? (
            <RefreshCw className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
          ) : (
            <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
          )}
          {verifyMutation.isPending ? "Verifying Chain..." : "Verify Chain"}
        </Button>
      </div>

      {/* Chain Status Banner */}
      <div
        className={cn(
          "flex flex-wrap items-center justify-between gap-3 rounded border p-4",
          chainValid
            ? "border-emerald-300 bg-emerald-50 text-emerald-950"
            : "border-red-300 bg-red-50 text-red-950"
        )}
        role="status"
      >
        <div className="flex items-start gap-3">
          {chainValid ? (
            <CheckCircle2
              className="mt-0.5 h-5 w-5 shrink-0 text-emerald-700"
              aria-hidden="true"
            />
          ) : (
            <ShieldAlert
              className="mt-0.5 h-5 w-5 shrink-0 text-red-700"
              aria-hidden="true"
            />
          )}
          <div>
            <div className="text-sm font-semibold">
              {chainValid
                ? "Audit Hash Chain Verified — Intact"
                : `Audit Hash Chain Tampered — Integrity Broken at AUD-${firstBrokenSeq ?? "?"}`}
            </div>
            <p className="text-xs opacity-90">
              {chainValid
                ? `All ${entries.length} sequential ledger entries link deterministically via SHA-256 prev_hash.`
                : "One or more records have been altered outside the append-only pipeline. Review sequence mismatch immediately."}
            </p>
          </div>
        </div>
        {lastVerifiedAt ? (
          <span className="font-mono text-[11px] opacity-80">
            Verified at {formatDateTime(lastVerifiedAt)}
          </span>
        ) : null}
      </div>

      {verifyError ? (
        <ErrorState
          error={verifyError}
          title="Audit chain verification request failed"
          onRetry={() => verifyMutation.mutate()}
        />
      ) : null}

      {entries.length === 0 ? (
        <EmptyState
          title="No audit entries recorded"
          description="Ledger entries will appear here as runs are created, processed, and reviewed."
        />
      ) : (
        <Card>
          <CardHeader>
            <div className="flex items-center justify-between">
              <CardTitle>Ledger Entries ({entries.length})</CardTitle>
              {USE_MOCKS ? <MockMarker /> : null}
            </div>
          </CardHeader>
          <CardContent className="p-0 overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-border bg-secondary/50 text-[11px] font-semibold text-muted-foreground">
                  <th className="px-4 py-2.5">Seq</th>
                  <th className="px-4 py-2.5">Timestamp</th>
                  <th className="px-4 py-2.5">Actor</th>
                  <th className="px-4 py-2.5">Action</th>
                  <th className="px-4 py-2.5">Entity</th>
                  <th className="px-4 py-2.5">Payload</th>
                  <th className="px-4 py-2.5">Prev Hash → Hash</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {entries.map((entry) => {
                  const isBroken =
                    !chainValid && firstBrokenSeq === entry.seq;
                  return (
                    <tr
                      key={entry.seq}
                      className={cn(
                        isBroken ? "bg-red-50/70" : "hover:bg-secondary/30"
                      )}
                    >
                      <td className="px-4 py-2.5 font-mono text-[11px] font-semibold tabular-nums">
                        AUD-{entry.seq}
                      </td>
                      <td className="px-4 py-2.5 font-mono text-[11px] whitespace-nowrap text-muted-foreground">
                        {formatDateTime(entry.ts)}
                      </td>
                      <td className="px-4 py-2.5">
                        <div className="font-medium text-foreground">
                          {entry.actor_name}
                        </div>
                        <div className="text-[11px] text-muted-foreground">
                          {ROLE_LABELS[entry.actor_role as Role] ?? entry.actor_role}
                        </div>
                      </td>
                      <td className="px-4 py-2.5">
                        <Badge variant={isBroken ? "danger" : "outline"}>
                          {entry.action}
                        </Badge>
                      </td>
                      <td className="px-4 py-2.5 font-mono text-[11px]">
                        <span className="text-muted-foreground">
                          {entry.entity_type}:
                        </span>{" "}
                        <span className="font-medium text-foreground">
                          {entry.entity_id}
                        </span>
                      </td>
                      <td className="px-4 py-2.5 font-mono text-[11px] text-muted-foreground max-w-[260px] truncate" title={JSON.stringify(entry.payload)}>
                        {JSON.stringify(entry.payload)}
                      </td>
                      <td className="px-4 py-2.5 font-mono text-[11px] text-muted-foreground">
                        <div title={entry.prev_hash}>
                          prev: {truncateHash(entry.prev_hash, 6)}
                        </div>
                        <div className="text-foreground" title={entry.hash}>
                          hash: {truncateHash(entry.hash, 6)}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
