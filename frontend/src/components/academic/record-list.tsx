"use client";

import { StudentName } from "@/components/academic/grade-table";
import { TEXTAREA } from "@/components/academic/lesson-dialog";
import { Field } from "@/components/ui/field";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import type { GradeSheet } from "@/lib/academic";

export interface RecordEdit {
  concept: string;
  report: string;
}

/** Conceito e parecer por aluno. O texto só chega a quem escreve no diário. */
export function RecordList({
  sheet,
  edits,
  onEdit,
}: {
  sheet: GradeSheet;
  edits: Record<string, RecordEdit>;
  onEdit: (memberId: string, value: RecordEdit) => void;
}) {
  const byConcept = sheet.scheme?.kind === "concept";
  const concepts = sheet.scheme?.concepts ?? [];
  const conceptName = (code: string) => {
    const label = concepts.find((c) => c.code === code)?.label;
    return label ? `${code} · ${label}` : code;
  };
  return (
    <ul
      aria-label={byConcept ? "Conceitos" : "Pareceres"}
      className="border-border bg-surface divide-border divide-y rounded-md border"
    >
      {sheet.rows.map((r) => {
        const id = r.section_enrollment_id;
        const value = edits[id] ?? { concept: r.concept, report: r.report };
        return (
          <li key={id} className="grid gap-3 p-4 lg:grid-cols-[16rem_1fr]">
            <div>
              <StudentName row={r} />
              {r.is_below && !(id in edits) ? (
                <StatusBadge tone="danger" className="mt-2">
                  Abaixo do esperado
                </StatusBadge>
              ) : null}
            </div>
            {sheet.can_edit ? (
              <div className="flex flex-col gap-3">
                {byConcept ? (
                  <Field id={`concept-${id}`} label="Conceito" className="sm:w-72">
                    {(c) => (
                      <Select
                        {...c}
                        aria-label={`Conceito de ${r.student_name}`}
                        value={value.concept}
                        onChange={(e) => onEdit(id, { ...value, concept: e.target.value })}
                      >
                        <option value="">Escolha</option>
                        {concepts.map((x) => (
                          <option key={x.code} value={x.code}>
                            {conceptName(x.code)}
                          </option>
                        ))}
                      </Select>
                    )}
                  </Field>
                ) : null}
                <Field
                  id={`report-${id}`}
                  label={byConcept ? "Observação" : "Parecer"}
                  optional={byConcept}
                >
                  {(c) => (
                    <textarea
                      {...c}
                      aria-label={`${byConcept ? "Observação" : "Parecer"} de ${r.student_name}`}
                      rows={byConcept ? 2 : 5}
                      maxLength={5000}
                      value={value.report}
                      onChange={(e) => onEdit(id, { ...value, report: e.target.value })}
                      className={TEXTAREA}
                    />
                  )}
                </Field>
              </div>
            ) : (
              <div className="text-sm">
                {byConcept ? (
                  <p className="font-semibold">{conceptName(r.concept) || "Sem conceito"}</p>
                ) : null}
                {r.report ? (
                  <p className="whitespace-pre-line">{r.report}</p>
                ) : r.has_report ? (
                  <p className="text-text-muted">
                    Parecer registrado. O texto aparece só para o professor e a Direção.
                  </p>
                ) : byConcept ? null : (
                  <p className="text-text-muted">Sem parecer</p>
                )}
              </div>
            )}
          </li>
        );
      })}
    </ul>
  );
}
