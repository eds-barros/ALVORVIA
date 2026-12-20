import {
  AssignmentDeleteButton,
  AssignmentDialog,
  SectionDeleteButton,
  SectionFormDialog,
  SectionStatusButton,
} from "@/components/curriculum/classes";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { formatDate, offerStatus, shiftLabel, teachingRoleLabel } from "@/lib/curriculum";

type Section = components["schemas"]["Section"];
type OfferOptions = components["schemas"]["OfferOptions"];

/** Turmas-disciplina com professores alocados; ações de gestão quando há permissão. */
export function SectionsTable({
  sections,
  caption,
  options,
  unitId,
}: {
  sections: readonly Section[];
  caption: string;
  options: OfferOptions | null;
  unitId: string;
}) {
  return (
    <Table caption={caption}>
      <THead>
        <tr>
          <Th>Disciplina</Th>
          <Th>Turno</Th>
          <Th>Vagas</Th>
          <Th>Sala</Th>
          <Th>Professores</Th>
          <Th>Situação</Th>
          {options ? <Th>Ações</Th> : null}
        </tr>
      </THead>
      <TBody>
        {sections.map((s) => {
          const status = offerStatus(s.status);
          const editable = s.status !== "closed" && s.status !== "cancelled";
          return (
            <tr key={s.id}>
              <Td>
                <span className="font-medium">{s.subject_name}</span>
                <span className="text-text-muted block text-xs">
                  {s.code} · {s.period_name}
                </span>
              </Td>
              <Td>{shiftLabel(s.shift)}</Td>
              <Td>{s.effective_capacity}</Td>
              <Td>{s.room_code ?? "—"}</Td>
              <Td>
                {s.assignments.length === 0 ? (
                  <span className="text-text-muted">Sem professor</span>
                ) : (
                  <ul className="grid gap-1">
                    {s.assignments.map((a) => (
                      <li key={a.id} className="flex flex-wrap items-center gap-x-2">
                        <span>{a.teacher_name}</span>
                        <span className="text-text-muted text-xs">
                          {teachingRoleLabel(a.role)} · {formatDate(a.valid_from)} a{" "}
                          {formatDate(a.valid_until)}
                        </span>
                        {options && editable ? (
                          <span className="inline-flex">
                            <AssignmentDialog section={s} teachers={options.teachers} initial={a} />
                            <AssignmentDeleteButton assignment={a} />
                          </span>
                        ) : null}
                      </li>
                    ))}
                  </ul>
                )}
              </Td>
              <Td>
                <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
              </Td>
              {options ? (
                <Td>
                  <span className="inline-flex flex-wrap items-center">
                    {editable ? (
                      <>
                        <AssignmentDialog section={s} teachers={options.teachers} />
                        <SectionFormDialog unitId={unitId} options={options} initial={s} />
                      </>
                    ) : null}
                    <SectionStatusButton section={s} />
                    <SectionDeleteButton section={s} />
                  </span>
                </Td>
              ) : null}
            </tr>
          );
        })}
      </TBody>
    </Table>
  );
}
