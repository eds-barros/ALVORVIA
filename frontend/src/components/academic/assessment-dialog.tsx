"use client";

import { useState, type FormEvent } from "react";

import { ReasonField } from "@/components/academic/reason-field";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import type { GradeSheet } from "@/lib/academic";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";

type Assessment = GradeSheet["assessments"][number];

const decimal = (value: string) => String(Number(value)).replace(".", ",");

/** Cria, altera ou exclui uma avaliação da etapa. A recuperação só tem data. */
export function AssessmentDialog({
  sheet,
  target,
  onClose,
  onSaved,
}: {
  sheet: GradeSheet;
  /** Avaliação a alterar, ou o tipo da nova. */
  target: Assessment | "regular" | "recovery";
  onClose: () => void;
  onSaved: (sheet: GradeSheet) => void;
}) {
  const { run, pending, error } = useAction();
  const [reason, setReason] = useState("");
  const [deleting, setDeleting] = useState(false);
  const item = typeof target === "string" ? null : target;
  const isRecovery = (item?.kind ?? target) === "recovery";
  const scheme = sheet.scheme;
  const title = isRecovery ? "Recuperação da etapa" : item ? "Editar avaliação" : "Nova avaliação";
  const blocked = sheet.needs_reason && !reason.trim();
  const err = (name: string) => {
    const message = error?.fieldErrors[name];
    return message ? { error: message } : {};
  };

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const text = (name: string) => String(form.get(name) ?? "").trim();
    const body = {
      stage_id: sheet.stage.id,
      name: text("name"),
      kind: isRecovery ? "recovery" : "regular",
      weight: text("weight").replace(",", ".") || (item?.weight ?? "1"),
      max_score: text("max_score").replace(",", ".") || null,
      date: text("date") || null,
      reason,
    };
    const result = await run(
      () =>
        item
          ? bff<GradeSheet>("PUT", `academic/assessments/${item.id}`, body)
          : bff<GradeSheet>("POST", `academic/sections/${sheet.section.id}/assessments`, body),
      { refresh: false },
    );
    if (result.ok) onSaved(result.data);
  }

  async function remove() {
    if (!item) return;
    const query = reason ? `?${new URLSearchParams({ reason })}` : "";
    const removed = await run(() => bff("DELETE", `academic/assessments/${item.id}${query}`), {
      refresh: false,
    });
    if (!removed.ok) return;
    const fresh = await run(
      () =>
        bff<GradeSheet>(
          "GET",
          `academic/sections/${sheet.section.id}/grades?stage_id=${sheet.stage.id}`,
        ),
      { refresh: false },
    );
    if (fresh.ok) onSaved(fresh.data);
  }

  return (
    <Dialog open onOpenChange={(open) => (open ? undefined : onClose())}>
      <DialogContent className="max-h-[calc(100dvh-2rem)] overflow-y-auto">
        <DialogTitle>{title}</DialogTitle>
        <DialogDescription>
          {isRecovery
            ? "Uma por etapa, valendo a nota máxima. Lance a nota só de quem fez."
            : `Entra na nota da etapa (${sheet.stage.name}).`}
        </DialogDescription>
        <form onSubmit={submit} noValidate className="flex flex-col gap-4">
          {error ? (
            <InlineAlert tone="danger" title="Não foi possível salvar">
              {error.detail}
            </InlineAlert>
          ) : null}
          {isRecovery ? null : (
            <>
              <Field id="assessment-name" label="Nome" {...err("name")}>
                {(c) => (
                  <Input
                    {...c}
                    name="name"
                    maxLength={60}
                    autoComplete="off"
                    defaultValue={item?.name ?? ""}
                  />
                )}
              </Field>
              <div className="grid gap-4 sm:grid-cols-2">
                <Field id="assessment-max" label="Vale até" {...err("max_score")}>
                  {(c) => (
                    <Input
                      {...c}
                      name="max_score"
                      inputMode="decimal"
                      defaultValue={decimal(item?.max_score ?? scheme?.max_value ?? "10")}
                    />
                  )}
                </Field>
                {scheme?.stage_formula === "weighted" ? (
                  <Field id="assessment-weight" label="Peso" {...err("weight")}>
                    {(c) => (
                      <Input
                        {...c}
                        name="weight"
                        inputMode="decimal"
                        defaultValue={decimal(item?.weight ?? "1")}
                      />
                    )}
                  </Field>
                ) : null}
              </div>
            </>
          )}
          <Field id="assessment-date" label="Data" optional {...err("date")}>
            {(c) => (
              <Input
                {...c}
                name="date"
                type="date"
                min={sheet.stage.start_date}
                max={sheet.stage.end_date}
                defaultValue={item?.date ?? ""}
              />
            )}
          </Field>
          {sheet.needs_reason ? (
            <ReasonField id="assessment-reason" value={reason} onChange={setReason} />
          ) : null}
          {deleting ? (
            <InlineAlert
              tone="warning"
              title="Excluir esta avaliação?"
              action={
                <Button
                  variant="danger"
                  size="sm"
                  loading={pending}
                  disabled={blocked}
                  onClick={() => void remove()}
                >
                  Excluir avaliação e notas
                </Button>
              }
            >
              As notas lançadas nela são apagadas. A exclusão fica na auditoria.
            </InlineAlert>
          ) : null}
          <div className="flex flex-wrap justify-end gap-2">
            {item && !deleting ? (
              <Button variant="ghost" className="mr-auto" onClick={() => setDeleting(true)}>
                Excluir
              </Button>
            ) : null}
            <Button variant="secondary" onClick={onClose}>
              Voltar
            </Button>
            <Button type="submit" loading={pending} disabled={blocked}>
              Salvar
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
