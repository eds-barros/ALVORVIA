"use client";

import { Accessibility } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { attendanceLabel, attendanceShort, type AttendanceStatus } from "@/lib/academic";
import type { components } from "@/lib/api/schema";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { cn } from "@/lib/utils";

type Entry = components["schemas"]["RosterEntry"];
type Mark = { status: AttendanceStatus; justification: string };

const TONE: Record<AttendanceStatus, string> = {
  present: "bg-success-surface text-success border-success/30",
  absent: "bg-danger-surface text-danger border-danger/30",
  justified: "bg-warning-surface text-warning border-warning/30",
};

/**
 * Chamada (T-302): todos começam presentes; um toque alterna presente e falta. A falta pode ser
 * justificada com o motivo. Tudo é gravado de uma vez.
 */
export function AttendanceSheet({
  lessonId,
  roster,
  isTaken,
  canEdit,
  needsReason,
}: {
  lessonId: string;
  roster: Entry[];
  isTaken: boolean;
  canEdit: boolean;
  needsReason: boolean;
}) {
  const { run, pending, error } = useAction();
  const [marks, setMarks] = useState<Record<string, Mark>>(() =>
    Object.fromEntries(
      roster.map((r) => [
        r.section_enrollment_id,
        { status: r.status, justification: r.justification },
      ]),
    ),
  );
  const [reason, setReason] = useState("");
  const [saved, setSaved] = useState(false);
  const absent = roster.filter((r) => marks[r.section_enrollment_id]?.status !== "present").length;
  const lacksNote = Object.values(marks).some(
    (m) => m.status === "justified" && !m.justification.trim(),
  );

  function mark(id: string, change: Partial<Mark>) {
    setSaved(false);
    setMarks((old) => ({ ...old, [id]: { ...old[id]!, ...change } }));
  }

  async function save() {
    const entries = Object.entries(marks).map(([section_enrollment_id, m]) => ({
      section_enrollment_id,
      ...m,
    }));
    const result = await run(() =>
      bff("PUT", `academic/lessons/${lessonId}/attendance`, { entries, reason }),
    );
    setSaved(result.ok);
  }

  return (
    <div className="flex flex-col gap-4">
      <p className="text-sm" aria-live="polite">
        <strong>{roster.length}</strong> alunos · {roster.length - absent} presentes · {absent}{" "}
        faltas
      </p>
      {!isTaken && canEdit ? (
        <p className="text-text-muted text-sm">
          Todos começam presentes. Toque no aluno para marcar a falta e salve no fim.
        </p>
      ) : null}
      <ul
        aria-label="Chamada"
        className="border-border bg-surface divide-border divide-y rounded-md border"
      >
        {roster.map((r) => {
          const id = r.section_enrollment_id;
          const m = marks[id]!;
          return (
            <li key={id} className="flex flex-col gap-2 p-2">
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={!canEdit}
                  aria-label={`${r.student_name}, ${attendanceLabel(m.status)}`}
                  onClick={() =>
                    mark(id, { status: m.status === "present" ? "absent" : "present" })
                  }
                  className="hover:bg-surface-muted flex min-h-11 flex-1 items-center justify-between gap-3 rounded-md px-2 text-left disabled:pointer-events-none"
                >
                  <span>
                    <span className="block font-medium">{r.student_name}</span>
                    <span className="text-text-muted block text-xs">
                      RA {r.registration_number}
                    </span>
                  </span>
                  <span
                    aria-hidden="true"
                    className={cn(
                      "inline-flex h-8 w-10 shrink-0 items-center justify-center rounded-md border text-sm font-semibold",
                      TONE[m.status],
                    )}
                  >
                    {attendanceShort(m.status)}
                  </span>
                </button>
                {canEdit && m.status !== "present" ? (
                  <Button
                    size="lg"
                    variant="ghost"
                    className="px-3 text-sm"
                    aria-label={`${m.status === "absent" ? "Justificar a" : "Remover a justificativa da"} falta de ${r.student_name}`}
                    onClick={() =>
                      mark(id, { status: m.status === "absent" ? "justified" : "absent" })
                    }
                  >
                    {m.status === "absent" ? "Justificar" : "Sem justificativa"}
                  </Button>
                ) : null}
              </div>
              {m.status === "justified" && canEdit ? (
                <Field
                  id={`note-${id}`}
                  label="Motivo da falta"
                  hint="A falta justificada continua contando no limite de faltas."
                  className="px-2 pb-2"
                >
                  {(c) => (
                    <Input
                      {...c}
                      value={m.justification}
                      maxLength={300}
                      autoComplete="off"
                      onChange={(e) => mark(id, { justification: e.target.value })}
                    />
                  )}
                </Field>
              ) : null}
              {r.accommodations.length > 0 ? (
                <details className="px-2 text-sm">
                  <summary className="text-info cursor-pointer">
                    <Accessibility aria-hidden="true" className="mr-1 inline size-4" />
                    Adaptação em sala
                  </summary>
                  <ul className="mt-1 list-disc pl-6">
                    {r.accommodations.map((text) => (
                      <li key={text}>{text}</li>
                    ))}
                  </ul>
                </details>
              ) : null}
            </li>
          );
        })}
      </ul>
      {canEdit ? (
        <>
          {needsReason ? (
            <Field
              id="attendance-reason"
              label="Justificativa da correção"
              hint="Você está corrigindo o diário em exceção. O texto fica na auditoria."
            >
              {(c) => (
                <Input
                  {...c}
                  value={reason}
                  maxLength={1000}
                  autoComplete="off"
                  onChange={(e) => setReason(e.target.value)}
                />
              )}
            </Field>
          ) : null}
          {error ? (
            <InlineAlert tone="danger" title="A chamada não foi salva">
              {error.detail}
            </InlineAlert>
          ) : null}
          {saved ? (
            <InlineAlert tone="success" title="Chamada salva">
              {absent === 0 ? "Todos presentes." : `${absent} falta(s) registrada(s).`}
            </InlineAlert>
          ) : null}
          <Button
            size="lg"
            className="sm:self-start"
            loading={pending}
            disabled={lacksNote || (needsReason && !reason.trim())}
            onClick={() => void save()}
          >
            Salvar chamada
          </Button>
          {lacksNote ? (
            <p className="text-warning text-sm">Informe o motivo de cada falta justificada.</p>
          ) : null}
        </>
      ) : null}
    </div>
  );
}
