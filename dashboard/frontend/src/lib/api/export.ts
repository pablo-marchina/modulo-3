import { toCsv, type CsvColumn } from "@/lib/csv";
import type { ExportColumn, ExportFile, ExportRequest, PotentialRow, RankingRow } from "./types";

function csvColumns<Row>(columns: ExportColumn<Row>[]): CsvColumn<Row>[] {
  return columns.map((column) => ({
    header: column.header,
    value: (row) => row[column.key] as string | number | boolean | null,
  }));
}

/**
 * Writes the rows of an export request as a CSV file. Both data sources use it, so the file is the
 * same whether the rows come from the synthetic source or from the dashboard API.
 */
export function buildExportFile(
  request: ExportRequest,
  rows: PotentialRow[] | RankingRow[],
  period: string,
): ExportFile {
  if (request.table === "potential") {
    return {
      filename: `potential_${period}.csv`,
      mimeType: "text/csv",
      content: toCsv(csvColumns(request.columns), rows as PotentialRow[]),
    };
  }
  return {
    filename: `rankings_${request.params.level}_${period}.csv`,
    mimeType: "text/csv",
    content: toCsv(csvColumns(request.columns), rows as RankingRow[]),
  };
}
