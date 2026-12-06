import { useState } from "react";
import { Download, FileSpreadsheet, FileText, Loader2 } from "lucide-react";
import { api, normalizeError } from "@/api/client";
import { Button } from "@/components/ui/button";
import type { ApiErrorDetail } from "@/types/frontend";

export function ExportActions({
  runId,
  disabled = false,
  compact = false,
  onError,
}: {
  runId: string | null;
  disabled?: boolean;
  compact?: boolean;
  onError?: (detail: ApiErrorDetail) => void;
}) {
  const [downloading, setDownloading] = useState<"pdf" | "xlsx" | null>(null);
  const [localError, setLocalError] = useState<string | null>(null);

  const handleDownload = async (format: "pdf" | "xlsx") => {
    if (!runId) return;
    setLocalError(null);
    setDownloading(format);
    try {
      const { blob, filename } = await api.exportAnnexure(runId, format);
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = filename;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      const detail = normalizeError(err);
      if (onError) {
        onError(detail);
      } else {
        setLocalError(`${detail.code}: ${detail.message}`);
      }
    } finally {
      setDownloading(null);
    }
  };

  return (
    <div className="flex flex-col items-end gap-1">
      <div className="flex items-center gap-2">
        <Button
          variant="outline"
          size={compact ? "sm" : "default"}
          disabled={!runId || disabled || downloading !== null}
          onClick={() => void handleDownload("pdf")}
        >
          {downloading === "pdf" ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
          ) : (
            <FileText className="h-3.5 w-3.5" aria-hidden="true" />
          )}
          <span>Export PDF</span>
        </Button>
        <Button
          variant="outline"
          size={compact ? "sm" : "default"}
          disabled={!runId || disabled || downloading !== null}
          onClick={() => void handleDownload("xlsx")}
        >
          {downloading === "xlsx" ? (
            <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
          ) : (
            <FileSpreadsheet className="h-3.5 w-3.5" aria-hidden="true" />
          )}
          <span>Export XLSX</span>
        </Button>
      </div>
      {localError ? (
        <span className="text-[11px] font-medium text-red-700" role="alert">
          <Download className="mr-1 inline h-3 w-3" aria-hidden="true" />
          {localError}
        </span>
      ) : null}
    </div>
  );
}
