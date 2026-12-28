import Link from "next/link";

import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { documentStatus, enrollmentStatus } from "@/lib/enrollment";

type Row = components["schemas"]["PendingDocumentsRow"];

/** Uma linha por matrícula, com cada documento que falta e de quem ele é (C10.3). */
export function PendingDocumentsTable({
  rows,
  canOpenDocuments,
}: {
  rows: Row[];
  canOpenDocuments: boolean;
}) {
  return (
    <Table caption="Documentos pendentes por aluno">
      <THead>
        <tr>
          <Th>Aluno</Th>
          <Th>Documentos pendentes</Th>
          <Th>Matrícula</Th>
        </tr>
      </THead>
      <TBody>
        {rows.map((row) => {
          const enrollment = enrollmentStatus(row.enrollment_status);
          return (
            <tr key={row.enrollment_id} className="align-top">
              <Td>
                <Link
                  href={`/app/matriculas/${row.enrollment_id}`}
                  className="text-link font-medium underline-offset-2 hover:underline"
                >
                  {row.student_name}
                </Link>
                <span className="text-text-muted block font-mono text-xs">
                  RA {row.registration_number}
                </span>
                <span className="text-text-muted block text-xs">
                  {[row.class_group_name, row.unit_name].filter(Boolean).join(", ")}
                </span>
              </Td>
              <Td>
                <ul className="flex max-w-md min-w-44 flex-col gap-2">
                  {row.documents.map((d) => {
                    const status = documentStatus(d.status);
                    return (
                      <li
                        key={`${d.person_id}-${d.kind}`}
                        className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1"
                      >
                        <span>
                          {canOpenDocuments ? (
                            <Link
                              href={`/app/pessoas/${d.person_id}?aba=documentos`}
                              aria-label={`${d.kind_label}: abrir documentos de ${d.person_name}`}
                              className="text-link font-medium underline-offset-2 hover:underline"
                            >
                              {d.kind_label}
                            </Link>
                          ) : (
                            <span className="font-medium">{d.kind_label}</span>
                          )}
                          <span className="text-text-muted block text-xs">
                            {d.holder === "student" ? "Do aluno" : `De ${d.person_name}`}
                          </span>
                        </span>
                        <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
                      </li>
                    );
                  })}
                </ul>
              </Td>
              <Td>
                <StatusBadge tone={enrollment.tone}>{enrollment.label}</StatusBadge>
                {row.blocks_confirmation ? (
                  <span className="text-text-muted block pt-1 text-xs">Impede efetivar</span>
                ) : null}
              </Td>
            </tr>
          );
        })}
      </TBody>
    </Table>
  );
}
