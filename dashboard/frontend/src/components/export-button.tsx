"use client";

import { useExportTable } from "@/lib/api/hooks";
import type { ExportRequest } from "@/lib/api/types";
import { downloadText } from "@/lib/download";

/** Downloads the table on screen as a CSV file, with the filters the view is using. */
export function ExportButton({ request, disabled = false }: { request: ExportRequest; disabled?: boolean }) {
  const exportTable = useExportTable();

  const run = () =>
    exportTable.mutate(request, {
      onSuccess: (file) => downloadText(file.filename, file.content, file.mimeType),
    });

  return (
    <div className="flex flex-col items-start gap-1">
      <button
        type="button"
        onClick={run}
        disabled={disabled || exportTable.isPending}
        className="rounded-md border border-slate-300 bg-white px-3 py-1.5 text-sm font-medium text-slate-800 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
      >
        {exportTable.isPending ? "Preparing file..." : "Export CSV"}
      </button>
      {exportTable.isError && (
        <p role="alert" className="text-xs text-red-700">
          The file could not be prepared. Try again.
        </p>
      )}
    </div>
  );
}
