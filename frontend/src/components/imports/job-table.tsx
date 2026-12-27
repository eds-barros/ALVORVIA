import Link from "next/link";

import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { formatDateTime } from "@/lib/format";
import { jobStatus } from "@/lib/imports";

/** Lotes enviados, de cadastros, matrículas ou saldos. */
export function ImportJobTable({ jobs }: { jobs: components["schemas"]["ImportJob"][] }) {
  return (
    <Table caption="Lotes de importação">
      <THead>
        <tr>
          <Th>Arquivo</Th>
          <Th>Origem</Th>
          <Th>Enviado em</Th>
          <Th>Linhas</Th>
          <Th>Situação</Th>
        </tr>
      </THead>
      <TBody>
        {jobs.map((job) => {
          const label = jobStatus(job.status);
          return (
            <tr key={job.id}>
              <Td>
                <Link
                  href={`/app/importacao/${job.id}`}
                  className="text-link font-medium underline-offset-4 hover:underline"
                >
                  {job.file_name}
                </Link>
              </Td>
              <Td>{job.source_system}</Td>
              <Td>{formatDateTime(job.created_at)}</Td>
              <Td>
                {job.total_rows}
                <span className="text-text-muted block text-xs">
                  {job.status === "completed"
                    ? `${job.imported_rows} importada(s), ${job.failed_rows} falha(s)`
                    : `${job.valid_rows + job.warning_rows} prontas, ${job.invalid_rows} rejeitada(s)`}
                </span>
              </Td>
              <Td>
                <StatusBadge tone={label.tone}>{label.label}</StatusBadge>
              </Td>
            </tr>
          );
        })}
      </TBody>
    </Table>
  );
}
