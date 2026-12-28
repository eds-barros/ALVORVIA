"use client";

import { useState } from "react";

import { Select } from "@/components/ui/select";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import { formatGrade, formatHours, gradeText, parseGrade, type GradeSheet } from "@/lib/academic";
import { cn } from "@/lib/utils";

export const cellKey = (assessmentId: string, memberId: string) => `${assessmentId}:${memberId}`;

/** Nome do aluno na grade, com o RA e a saída da turma. */
export function StudentName({ row }: { row: GradeSheet["rows"][number] }) {
  return (
    <>
      <span className="font-medium">{row.student_name}</span>
      <span className="text-text-muted block text-xs">
        RA {row.registration_number}
        {row.is_current ? "" : " · saiu da turma"}
      </span>
    </>
  );
}

/**
 * Grade de notas (T-304): avaliações em colunas. No celular mostra uma avaliação por vez.
 * As médias vêm do servidor e se atualizam ao salvar.
 */
export function GradeTable({
  sheet,
  edits,
  onEdit,
  onOpen,
}: {
  sheet: GradeSheet;
  /** Células alteradas e ainda não salvas. */
  edits: Record<string, string>;
  onEdit: (key: string, text: string) => void;
  onOpen: (assessment: GradeSheet["assessments"][number]) => void;
}) {
  const { assessments, rows, can_edit } = sheet;
  const [picked, setPicked] = useState("");
  const shown = assessments.some((a) => a.id === picked) ? picked : assessments[0]?.id;
  const hasRecovery = assessments.some((a) => a.kind === "recovery");

  function next(column: number, row: number) {
    const target = document.getElementById(`grade-${column}-${row}`);
    if (target instanceof HTMLInputElement) {
      target.focus();
      target.select();
    }
  }

  return (
    <div className="flex flex-col gap-3">
      <label className="flex flex-col gap-1 text-sm sm:hidden">
        <span className="font-medium">Avaliação</span>
        <Select value={shown} onChange={(e) => setPicked(e.target.value)}>
          {assessments.map((a) => (
            <option key={a.id} value={a.id}>
              {a.name}
            </option>
          ))}
        </Select>
      </label>
      <Table caption={`Notas da etapa ${sheet.stage.name}`}>
        <THead>
          <tr>
            <Th className="bg-surface-muted sticky left-0 z-10">Aluno</Th>
            {assessments.map((a) => (
              <Th key={a.id} className={cn("text-center", a.id !== shown && "max-sm:hidden")}>
                {can_edit ? (
                  <button
                    type="button"
                    className="text-link underline-offset-2 hover:underline"
                    aria-label={`Editar ${a.name}`}
                    onClick={() => onOpen(a)}
                  >
                    {a.name}
                  </button>
                ) : (
                  a.name
                )}
                <span className="block text-xs font-normal">
                  até {formatGrade(a.max_score)}
                  {sheet.scheme?.stage_formula === "weighted" && a.kind === "regular"
                    ? ` · peso ${formatGrade(a.weight)}`
                    : ""}
                </span>
              </Th>
            ))}
            <Th className="text-center max-sm:hidden">Faltas (horas-aula)</Th>
            {hasRecovery ? <Th className="text-center max-sm:hidden">Média</Th> : null}
            <Th className="text-center">Nota da etapa</Th>
          </tr>
        </THead>
        <TBody>
          {rows.map((r, index) => {
            const id = r.section_enrollment_id;
            const dirty = assessments.some((a) => cellKey(a.id, id) in edits);
            return (
              <tr key={id} className="bg-surface">
                <Td className="sticky left-0 z-10 bg-inherit">
                  <StudentName row={r} />
                </Td>
                {assessments.map((a, column) => {
                  const key = cellKey(a.id, id);
                  const saved = gradeText(r.scores.find((s) => s.assessment_id === a.id));
                  const text = edits[key] ?? saved;
                  return (
                    <Td
                      key={a.id}
                      className={cn("text-center align-middle", a.id !== shown && "max-sm:hidden")}
                    >
                      {can_edit ? (
                        <input
                          id={`grade-${column}-${index}`}
                          aria-label={`${a.name} de ${r.student_name}`}
                          aria-invalid={parseGrade(text, a.max_score) ? undefined : true}
                          value={text}
                          inputMode="decimal"
                          autoComplete="off"
                          maxLength={7}
                          onChange={(e) => onEdit(key, e.target.value)}
                          onKeyDown={(e) => {
                            if (e.key !== "Enter") return;
                            e.preventDefault();
                            next(column, index + 1);
                          }}
                          className={cn(
                            "border-outline bg-surface text-text aria-[invalid=true]:border-danger h-11 w-20 rounded-full border px-2 text-center text-base sm:h-9",
                            key in edits && "border-brand",
                          )}
                        />
                      ) : (
                        text || "—"
                      )}
                    </Td>
                  );
                })}
                <Td className="text-center align-middle max-sm:hidden">
                  {formatHours(r.absent_hours)}
                </Td>
                {hasRecovery ? (
                  <Td className="text-center align-middle max-sm:hidden">
                    {dirty ? "…" : formatGrade(r.average)}
                  </Td>
                ) : null}
                <Td className="text-center align-middle">
                  {dirty ? (
                    <span className="text-text-muted">…</span>
                  ) : (
                    <span className={cn("font-semibold", r.is_below && "text-danger")}>
                      {formatGrade(r.final_average)}
                      {r.is_below ? (
                        <span className="block text-xs font-normal">abaixo da média</span>
                      ) : null}
                    </span>
                  )}
                </Td>
              </tr>
            );
          })}
        </TBody>
      </Table>
    </div>
  );
}
