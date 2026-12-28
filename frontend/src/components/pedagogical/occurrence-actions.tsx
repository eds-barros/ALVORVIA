"use client";

import { Archive, Ban, Send, UserCheck } from "lucide-react";
import { useState, type FormEvent, type ReactNode } from "react";

import { TEXTAREA } from "@/components/curriculum/catalog";
import { Button, type ButtonProps } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { MEASURES, type OccurrenceDetail } from "@/lib/occurrences";

type FieldErrors = (name: string) => { error?: string };

/** Uma etapa da ocorrência: botão, diálogo, formulário e chamada. */
function StepDialog({
  path,
  label,
  icon,
  title,
  description,
  confirm,
  variant = "secondary",
  submitVariant = "primary",
  body,
  onToggle,
  children,
}: {
  path: string;
  label: string;
  icon: ReactNode;
  title: string;
  description: string;
  confirm: string;
  variant?: ButtonProps["variant"];
  submitVariant?: ButtonProps["variant"];
  body: (text: (name: string) => string, form: FormData) => Record<string, unknown>;
  onToggle?: () => void;
  children: (err: FieldErrors) => ReactNode;
}) {
  const { run, pending, error, setError } = useAction();
  const [open, setOpen] = useState(false);

  function toggle(value: boolean) {
    setOpen(value);
    setError(null);
    onToggle?.();
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const text = (name: string) => String(form.get(name) ?? "").trim();
    const result = await run(() => bff("POST", path, body(text, form)));
    if (result.ok) toggle(false);
  }

  return (
    <Dialog open={open} onOpenChange={toggle}>
      <Button variant={variant} onClick={() => toggle(true)}>
        {icon}
        {label}
      </Button>
      <DialogContent>
        <DialogTitle>{title}</DialogTitle>
        <DialogDescription>{description}</DialogDescription>
        <form onSubmit={submit} noValidate className="flex flex-col gap-4">
          {error ? (
            <InlineAlert tone="danger" title="Não foi possível concluir">
              {error.detail}
            </InlineAlert>
          ) : null}
          {children((name) => {
            const message = error?.fieldErrors[name];
            return message ? { error: message } : {};
          })}
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => toggle(false)}>
              Voltar
            </Button>
            <Button type="submit" variant={submitVariant} loading={pending}>
              {confirm}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

const reasonField = (err: FieldErrors) => (
  <Field
    id="occurrence-reason"
    label="Motivo"
    hint="Uso interno: a família não lê este texto."
    {...err("reason")}
  >
    {(c) => <textarea {...c} name="reason" rows={3} maxLength={500} className={TEXTAREA} />}
  </Field>
);

function PublishDialog({ path, occurredOn }: { path: string; occurredOn: string }) {
  const [measure, setMeasure] = useState("none");
  return (
    <StepDialog
      path={`${path}/publish`}
      label="Comunicar a família"
      icon={<Send aria-hidden="true" />}
      title="Comunicar a família"
      description="O responsável legal lê no portal e recebe um aviso, sem o conteúdo. Depois de comunicada, a ocorrência não pode ser alterada, só cancelada."
      confirm="Comunicar"
      variant="primary"
      onToggle={() => setMeasure("none")}
      body={(text, form) => ({
        measure,
        family_message: text("message"),
        requires_acknowledgement: form.get("ack") === "on",
        suspension_start: text("start") || null,
        suspension_end: text("end") || null,
      })}
    >
      {(err) => (
        <>
          <Field
            id="occurrence-measure"
            label="Medida"
            hint="Siga o regimento da escola."
            {...err("measure")}
          >
            {(c) => (
              <Select {...c} value={measure} onChange={(e) => setMeasure(e.target.value)}>
                {MEASURES.map((m) => (
                  <option key={m.value} value={m.value}>
                    {m.label}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          {measure === "suspension" ? (
            <>
              <div className="grid gap-4 sm:grid-cols-2">
                <Field id="occurrence-start" label="Primeiro dia" {...err("suspension_start")}>
                  {(c) => <Input {...c} type="date" name="start" min={occurredOn} />}
                </Field>
                <Field id="occurrence-end" label="Último dia" {...err("suspension_end")}>
                  {(c) => <Input {...c} type="date" name="end" min={occurredOn} />}
                </Field>
              </div>
              <p className="text-text-muted text-sm">
                A suspensão fica só registrada: a chamada destes dias não muda sozinha.
              </p>
            </>
          ) : null}
          <Field
            id="occurrence-message"
            label="Texto para a família"
            hint="Não cite o nome de outros alunos."
            {...err("family_message")}
          >
            {(c) => (
              <textarea {...c} name="message" rows={5} maxLength={4000} className={TEXTAREA} />
            )}
          </Field>
          <label className="flex min-h-11 items-center gap-2 text-sm">
            <input type="checkbox" name="ack" className="size-4" defaultChecked />
            Pedir a ciência do responsável
          </label>
        </>
      )}
    </StepDialog>
  );
}

/** Próximos passos de quem analisa: comunicar ou arquivar; depois, registrar a ciência ou cancelar. */
export function OccurrenceActions({ item }: { item: OccurrenceDetail }) {
  const path = `pedagogical/occurrences/${item.id}`;
  if (!item.can_manage) return null;
  if (item.status === "open") {
    return (
      <>
        <PublishDialog path={path} occurredOn={item.occurred_on} />
        <StepDialog
          path={`${path}/dismiss`}
          label="Arquivar"
          icon={<Archive aria-hidden="true" />}
          title="Arquivar sem comunicar"
          description="A ocorrência é encerrada e a família não é avisada. Não dá para reabrir."
          confirm="Arquivar"
          body={(text) => ({ reason: text("reason") })}
        >
          {reasonField}
        </StepDialog>
      </>
    );
  }
  if (item.status !== "published") return null;
  return (
    <>
      {item.requires_acknowledgement ? (
        <StepDialog
          path={`${path}/acknowledgement`}
          label="Ciência presencial"
          icon={<UserCheck aria-hidden="true" />}
          title="Registrar ciência presencial"
          description="Use quando o responsável tomou ciência na escola, em reunião ou por escrito."
          confirm="Registrar ciência"
          body={(text) => ({ person_name: text("person"), note: text("note") })}
        >
          {(err) => (
            <>
              <Field id="ack-person" label="Quem tomou ciência" {...err("person_name")}>
                {(c) => <Input {...c} name="person" maxLength={150} autoComplete="off" />}
              </Field>
              <Field
                id="ack-note"
                label="Como foi"
                hint="Exemplo: assinou a ficha na reunião com a Orientação."
                {...err("note")}
              >
                {(c) => (
                  <textarea {...c} name="note" rows={3} maxLength={500} className={TEXTAREA} />
                )}
              </Field>
            </>
          )}
        </StepDialog>
      ) : null}
      <StepDialog
        path={`${path}/cancel`}
        label="Cancelar ocorrência"
        icon={<Ban aria-hidden="true" />}
        title="Cancelar ocorrência"
        description="Para registro comunicado por engano. A família é avisada e continua vendo a ocorrência, marcada como cancelada. Não dá para desfazer."
        confirm="Cancelar ocorrência"
        submitVariant="danger"
        body={(text) => ({ reason: text("reason") })}
      >
        {reasonField}
      </StepDialog>
    </>
  );
}
