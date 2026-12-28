"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { StatusBadge } from "@/components/ui/status-badge";
import {
  formatFinal,
  formatPct,
  outcomeStatus,
  RESULTS_LIST,
  type ClassResult,
} from "@/lib/academic";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";

type Choice = "" | "approve" | "keep";
const TEXTAREA =
  "border-outline bg-transparent text-text placeholder:text-text-muted w-full rounded-lg border px-4 py-2.5 text-sm";

/** Conselho de classe da turma: participantes, registro e deliberações (T-141, RF-ACA-008). */
export function CouncilForm({ data, today }: { data: ClassResult; today: string }) {
  const router = useRouter();
  const { run, pending, error } = useAction();
  const council = data.council;
  const [form, setForm] = useState({
    held_on: council?.held_on ?? today,
    participants: council?.participants ?? "",
    notes: council?.notes ?? "",
  });
  const [decisions, setDecisions] = useState<Record<string, { choice: Choice; reason: string }>>(
    () =>
      Object.fromEntries(
        (council?.decisions ?? []).map((d) => [
          d.enrollment_id,
          { choice: d.choice, reason: d.reason ?? "" },
        ]),
      ),
  );
  const back = `${RESULTS_LIST}/${data.class_group_id}`;
  const students = data.students.filter((s) => s.can_deliberate);
  const missingReason = students.some((s) => {
    const d = decisions[s.enrollment_id];
    return d?.choice === "approve" && !d.reason.trim();
  });
  const err = (name: string) => {
    const message = error?.fieldErrors[name];
    return message ? { error: message } : {};
  };
  const change = (id: string, value: Partial<{ choice: Choice; reason: string }>) =>
    setDecisions((old) => ({
      ...old,
      [id]: { ...(old[id] ?? { choice: "", reason: "" }), ...value },
    }));

  async function submit(event: FormEvent) {
    event.preventDefault();
    const body = {
      ...form,
      decisions: students.flatMap((s) => {
        const d = decisions[s.enrollment_id];
        return d?.choice
          ? [{ enrollment_id: s.enrollment_id, choice: d.choice, reason: d.reason }]
          : [];
      }),
    };
    const result = await run(
      () => bff("PUT", `academic/results/${data.class_group_id}/council`, body),
      { refresh: false },
    );
    if (result.ok) router.push(back);
  }

  return (
    <>
      <PageHeader
        title="Conselho de classe"
        description={`${data.class_group_name} · ${data.level_name} · ${data.period_name}`}
        breadcrumbs={[
          { label: "Resultado final", href: RESULTS_LIST },
          { label: data.class_group_name, href: back },
          { label: "Conselho de classe" },
        ]}
      />
      <form onSubmit={submit} noValidate className="flex max-w-4xl flex-col gap-6">
        {council ? (
          <InlineAlert tone="info" title="Conselho já registrado">
            Ao salvar, a ata ganha uma nova versão. A anterior fica guardada.
          </InlineAlert>
        ) : null}
        <div className="grid gap-4 sm:grid-cols-[12rem_1fr]">
          <Field id="council-date" label="Data da reunião" {...err("held_on")}>
            {(c) => (
              <Input
                {...c}
                type="date"
                max={today}
                value={form.held_on}
                onChange={(e) => setForm({ ...form, held_on: e.target.value })}
              />
            )}
          </Field>
          <Field
            id="council-participants"
            label="Participantes"
            hint="Nome e função de cada um."
            {...err("participants")}
          >
            {(c) => (
              <textarea
                {...c}
                rows={3}
                maxLength={5000}
                className={TEXTAREA}
                value={form.participants}
                onChange={(e) => setForm({ ...form, participants: e.target.value })}
              />
            )}
          </Field>
        </div>
        <Field id="council-notes" label="Registro da reunião" optional {...err("notes")}>
          {(c) => (
            <textarea
              {...c}
              rows={4}
              maxLength={5000}
              className={TEXTAREA}
              value={form.notes}
              onChange={(e) => setForm({ ...form, notes: e.target.value })}
            />
          )}
        </Field>

        <section aria-labelledby="council-students" className="flex flex-col gap-3">
          <h2 id="council-students" className="font-semibold">
            Alunos em deliberação
          </h2>
          {students.length === 0 ? (
            <p className="text-text-muted text-sm">
              Nenhum aluno com situação que o conselho possa mudar. A ata pode ser registrada mesmo
              assim.
            </p>
          ) : (
            <ul className="flex flex-col gap-3">
              {students.map((s) => {
                const status = outcomeStatus(s.base_status);
                const d = decisions[s.enrollment_id] ?? { choice: "", reason: "" };
                const below = s.subjects.filter((x) => outcomeStatus(x.status).tone !== "success");
                return (
                  <li
                    key={s.enrollment_id}
                    className="border-border bg-surface flex flex-col gap-3 rounded-md border p-4"
                  >
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-medium">{s.student_name}</span>
                      <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
                    </div>
                    <p className="text-text-muted text-sm">
                      Frequência {formatPct(s.attendance_pct)}
                      {below.map(
                        (x) => ` · ${x.subject_name} ${x.concept || formatFinal(x.final_average)}`,
                      )}
                    </p>
                    <fieldset className="flex flex-wrap gap-x-5">
                      <legend className="sr-only">Deliberação sobre {s.student_name}</legend>
                      {(
                        [
                          ["", "Sem deliberação"],
                          ["keep", "Manter o resultado"],
                          ["approve", "Aprovar"],
                        ] as const
                      ).map(([value, label]) => (
                        <label key={value} className="flex min-h-11 items-center gap-2 text-sm">
                          <input
                            type="radio"
                            className="size-4"
                            name={`choice-${s.enrollment_id}`}
                            checked={d.choice === value}
                            onChange={() => change(s.enrollment_id, { choice: value })}
                          />
                          {label}
                        </label>
                      ))}
                    </fieldset>
                    {d.choice ? (
                      <Field
                        id={`reason-${s.enrollment_id}`}
                        label="Motivo"
                        hint="Aparece na ata."
                        optional={d.choice === "keep"}
                      >
                        {(c) => (
                          <Input
                            {...c}
                            maxLength={1000}
                            autoComplete="off"
                            value={d.reason}
                            onChange={(e) => change(s.enrollment_id, { reason: e.target.value })}
                          />
                        )}
                      </Field>
                    ) : null}
                  </li>
                );
              })}
            </ul>
          )}
        </section>

        {error ? (
          <InlineAlert tone="danger" title="Não foi possível salvar">
            {error.detail}
          </InlineAlert>
        ) : null}
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={() => router.push(back)}>
            Voltar
          </Button>
          <Button
            type="submit"
            loading={pending}
            disabled={missingReason || !form.participants.trim()}
          >
            Salvar e gerar ata
          </Button>
        </div>
      </form>
    </>
  );
}
