"use client";

import { CalendarPlus, Pencil, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Button, type ButtonProps } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import type { Lesson } from "@/lib/academic";
import type { components } from "@/lib/api/schema";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";

type Detail = components["schemas"]["LessonDetail"];

export const TEXTAREA =
  "border-outline bg-transparent text-text w-full rounded-lg border px-4 py-2.5 text-base aria-[invalid=true]:border-danger";

export interface LessonDialogProps {
  sectionId: string;
  /** Rota da aula na área atual, sem o id: `/app/professor/aulas`. */
  lessonBase: string;
  today: string;
  lesson?: Lesson;
  /** Direção em exceção: pede a justificativa auditada. */
  asksReason?: boolean;
  size?: ButtonProps["size"];
}

/** Registra uma aula (e abre a chamada) ou altera data, carga, plano e conteúdo (T-302). */
export function LessonDialog({
  sectionId,
  lessonBase,
  today,
  lesson,
  asksReason = false,
  size = "md",
}: LessonDialogProps) {
  const router = useRouter();
  const { run, pending, error, setError } = useAction();
  const [open, setOpen] = useState(false);
  const taken = Boolean(lesson?.attendance_taken_at);
  const id = lesson ? `lesson-${lesson.id}` : `lesson-new-${sectionId}`;
  const err = (name: string) => {
    const message = error?.fieldErrors[name];
    return message ? { error: message } : {};
  };

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const text = (name: string) => String(form.get(name) ?? "").trim();
    const body = {
      date: lesson && taken ? lesson.date : text("date"),
      class_hours: text("class_hours").replace(",", "."),
      plan: text("plan"),
      content: text("content"),
      reason: text("reason"),
    };
    const result = await run(
      () =>
        lesson
          ? bff<Detail>("PUT", `academic/lessons/${lesson.id}`, body)
          : bff<Detail>("POST", `academic/sections/${sectionId}/lessons`, body),
      { refresh: Boolean(lesson) },
    );
    if (!result.ok) return;
    setOpen(false);
    if (!lesson) router.push(`${lessonBase}/${result.data.lesson.id}`);
  }

  function toggle(value: boolean) {
    setOpen(value);
    setError(null);
  }

  return (
    <Dialog open={open} onOpenChange={toggle}>
      <Button size={size} variant={lesson ? "secondary" : "primary"} onClick={() => toggle(true)}>
        {lesson ? <Pencil aria-hidden="true" /> : <CalendarPlus aria-hidden="true" />}
        {lesson ? "Editar aula" : "Registrar aula"}
      </Button>
      <DialogContent className="max-h-[calc(100dvh-2rem)] overflow-y-auto">
        <DialogTitle>{lesson ? "Editar aula" : "Registrar aula"}</DialogTitle>
        <DialogDescription>
          {lesson
            ? "Mudar a carga ajusta as faltas já lançadas nesta aula."
            : "A chamada abre em seguida, com todos presentes. Uma data futura deixa a aula planejada."}
        </DialogDescription>
        <form onSubmit={submit} noValidate className="flex flex-col gap-4">
          {error ? (
            <InlineAlert tone="danger" title="Não foi possível salvar">
              {error.detail}
            </InlineAlert>
          ) : null}
          <div className="grid gap-4 sm:grid-cols-2">
            <Field
              id={`${id}-date`}
              label="Data"
              {...(taken ? { hint: "Não muda depois da chamada." } : {})}
              {...err("date")}
            >
              {(c) => (
                <Input
                  {...c}
                  name="date"
                  type="date"
                  defaultValue={lesson?.date ?? today}
                  disabled={taken}
                />
              )}
            </Field>
            <Field id={`${id}-hours`} label="Carga (horas-aula)" {...err("class_hours")}>
              {(c) => (
                <Input
                  {...c}
                  name="class_hours"
                  inputMode="decimal"
                  defaultValue={lesson ? String(Number(lesson.class_hours)).replace(".", ",") : "1"}
                />
              )}
            </Field>
          </div>
          <Field id={`${id}-plan`} label="Plano de aula" optional {...err("plan")}>
            {(c) => (
              <textarea
                {...c}
                name="plan"
                rows={3}
                maxLength={5000}
                defaultValue={lesson?.plan ?? ""}
                className={TEXTAREA}
              />
            )}
          </Field>
          <Field id={`${id}-content`} label="Conteúdo dado" optional {...err("content")}>
            {(c) => (
              <textarea
                {...c}
                name="content"
                rows={3}
                maxLength={5000}
                defaultValue={lesson?.content ?? ""}
                className={TEXTAREA}
              />
            )}
          </Field>
          {asksReason ? (
            <Field
              id={`${id}-reason`}
              label="Justificativa"
              hint="Você está corrigindo o diário em exceção. O texto fica na auditoria."
              {...err("reason")}
            >
              {(c) => <Input {...c} name="reason" maxLength={1000} autoComplete="off" />}
            </Field>
          ) : null}
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => toggle(false)}>
              Voltar
            </Button>
            <Button type="submit" loading={pending}>
              Salvar
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

/** Exclui uma aula registrada por engano. Com chamada feita, só a Direção, com justificativa. */
export function DeleteLessonDialog({
  lessonId,
  backHref,
  asksReason,
}: {
  lessonId: string;
  backHref: string;
  asksReason: boolean;
}) {
  const router = useRouter();
  const { run, pending, error, setError } = useAction();
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("");

  function toggle(value: boolean) {
    setOpen(value);
    setError(null);
    setReason("");
  }

  async function confirm() {
    const query = asksReason ? `?${new URLSearchParams({ reason })}` : "";
    const result = await run(() => bff("DELETE", `academic/lessons/${lessonId}${query}`), {
      refresh: false,
    });
    if (result.ok) router.push(backHref);
  }

  return (
    <Dialog open={open} onOpenChange={toggle}>
      <Button variant="ghost" onClick={() => toggle(true)}>
        <Trash2 aria-hidden="true" />
        Excluir aula
      </Button>
      <DialogContent>
        <DialogTitle>Excluir aula?</DialogTitle>
        <DialogDescription>
          O conteúdo e a chamada desta aula são apagados. A exclusão fica na auditoria.
        </DialogDescription>
        {error ? (
          <InlineAlert tone="danger" title="Não foi possível excluir">
            {error.detail}
          </InlineAlert>
        ) : null}
        {asksReason ? (
          <Field id="delete-reason" label="Justificativa">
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
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={() => toggle(false)}>
            Voltar
          </Button>
          <Button
            variant="danger"
            loading={pending}
            disabled={asksReason && !reason.trim()}
            onClick={() => void confirm()}
          >
            Excluir
          </Button>
        </div>
      </DialogContent>
    </Dialog>
  );
}
