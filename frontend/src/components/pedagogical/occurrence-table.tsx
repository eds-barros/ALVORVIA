import Link from "next/link";

import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import { formatDate } from "@/lib/format";
import { occurrenceStatus, severityLabel, type Occurrence } from "@/lib/occurrences";

/** Lista de ocorrências. `base` é a área de quem lê: gestão ou professor. */
export function OccurrenceTable({ items, base }: { items: Occurrence[]; base: string }) {
  return (
    <Table caption="Ocorrências">
      <THead>
        <tr>
          <Th>Aluno</Th>
          <Th>Data</Th>
          <Th>Tipo</Th>
          <Th>Situação</Th>
          <Th>Registrada por</Th>
        </tr>
      </THead>
      <TBody>
        {items.map((x) => {
          const status = occurrenceStatus(x);
          return (
            <tr key={x.id}>
              <Td className="min-w-48">
                <Link
                  href={`${base}/${x.id}`}
                  className="text-link font-medium underline-offset-2 hover:underline"
                >
                  {x.student_name}
                </Link>
                <span className="text-text-muted block text-xs">
                  {[x.class_group_name, x.unit_name].filter(Boolean).join(", ")}
                </span>
              </Td>
              <Td className="whitespace-nowrap">{formatDate(x.occurred_on)}</Td>
              <Td className="min-w-40">
                {x.type_name}
                <span className="text-text-muted block text-xs">
                  Gravidade {severityLabel(x.severity).toLowerCase()}
                </span>
              </Td>
              <Td className="whitespace-nowrap">
                <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
              </Td>
              <Td>{x.recorded_by_name}</Td>
            </tr>
          );
        })}
      </TBody>
    </Table>
  );
}
