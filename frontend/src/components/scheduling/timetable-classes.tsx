import Link from "next/link";

import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import { classStatus, plural, TIMETABLES, type TimetableClass } from "@/lib/timetable";

/** Turmas com a situação do quadro de horários. */
export function TimetableClasses({ rows }: { rows: readonly TimetableClass[] }) {
  return (
    <Table caption="Quadros de horários por turma">
      <THead>
        <tr>
          <Th>Turma</Th>
          <Th>Situação</Th>
          <Th>Turno</Th>
          <Th>Período letivo</Th>
          <Th>Unidade</Th>
        </tr>
      </THead>
      <TBody>
        {rows.map((r) => {
          const status = classStatus(r);
          return (
            <tr key={r.id}>
              <Td>
                <Link
                  href={`${TIMETABLES}/${r.id}`}
                  className="text-link font-medium underline-offset-4 hover:underline"
                >
                  {r.name}
                </Link>
              </Td>
              <Td>
                <span className="flex flex-wrap gap-1">
                  <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
                  {r.has_draft ? <StatusBadge tone="warning">Rascunho aberto</StatusBadge> : null}
                  {r.conflicts > 0 ? (
                    <StatusBadge tone="danger">
                      {plural(r.conflicts, "conflito", "conflitos")}
                    </StatusBadge>
                  ) : null}
                </span>
              </Td>
              <Td>{r.shift_label}</Td>
              <Td>{r.period_name}</Td>
              <Td>{r.unit_name}</Td>
            </tr>
          );
        })}
      </TBody>
    </Table>
  );
}
