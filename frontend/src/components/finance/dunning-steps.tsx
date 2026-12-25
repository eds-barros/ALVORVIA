"use client";

import { BellRing, Pencil, Plus, Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import {
  ConfirmDialog,
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { MAX_DUNNING_STEPS, offsetLabel, type DunningStep } from "@/lib/finance";

type When = "before" | "on" | "after";

function StepDialog({ item }: { item?: DunningStep }) {
  const { run, pending, error, setError } = useAction();
  const [open, setOpen] = useState(false);
  const offset = item?.offset_days ?? 5;
  const initial: When = offset < 0 ? "before" : offset === 0 ? "on" : "after";
  const [when, setWhen] = useState<When>(initial);
  const id = item?.id ?? "nova";
  const err = (name: string) => {
    const message = error?.fieldErrors[name];
    return message ? { error: message } : {};
  };

  function toggle(value: boolean) {
    setOpen(value);
    setError(null);
    setWhen(initial);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const days = Number.parseInt(String(form.get("days") ?? ""), 10);
    const body = {
      // Campo vazio vai como nulo, e a API aponta o erro no próprio campo.
      offset_days: when === "on" ? 0 : Number.isNaN(days) ? null : when === "before" ? -days : days,
      subject: String(form.get("subject")).trim(),
      message: String(form.get("message")).trim(),
      is_active: form.get("active") === "on",
    };
    const result = await run(() =>
      item
        ? bff("PUT", `finance/dunning/steps/${item.id}`, body)
        : bff("POST", "finance/dunning/steps", body),
    );
    if (result.ok) setOpen(false);
  }

  return (
    <Dialog open={open} onOpenChange={toggle}>
      {item ? (
        <Button
          variant="ghost"
          size="sm"
          aria-label={`Editar a etapa ${offsetLabel(item.offset_days)}`}
          title="Editar"
          onClick={() => toggle(true)}
        >
          <Pencil aria-hidden="true" />
        </Button>
      ) : (
        <Button onClick={() => toggle(true)}>
          <Plus aria-hidden="true" />
          Nova etapa
        </Button>
      )}
      <DialogContent>
        <DialogTitle>{item ? "Editar etapa" : "Nova etapa"}</DialogTitle>
        <DialogDescription>
          Cada responsável recebe uma mensagem por etapa, com todas as parcelas que estão nela.
        </DialogDescription>
        <form onSubmit={submit} noValidate className="flex flex-col gap-4">
          {error ? (
            <InlineAlert tone="danger" title="Não foi possível salvar">
              {error.detail}
            </InlineAlert>
          ) : null}
          <div className="grid gap-4 sm:grid-cols-2">
            <Field id={`step-when-${id}`} label="Quando enviar">
              {(c) => (
                <Select {...c} value={when} onChange={(e) => setWhen(e.target.value as When)}>
                  <option value="before">Antes do vencimento</option>
                  <option value="on">No dia do vencimento</option>
                  <option value="after">Depois do vencimento</option>
                </Select>
              )}
            </Field>
            {when === "on" ? null : (
              <Field
                id={`step-days-${id}`}
                label="Dias"
                hint={when === "before" ? "De 1 a 30" : "De 1 a 90"}
                {...err("offset_days")}
              >
                {(c) => (
                  <Input
                    {...c}
                    name="days"
                    type="number"
                    min={1}
                    max={when === "before" ? 30 : 90}
                    defaultValue={Math.abs(offset) || ""}
                  />
                )}
              </Field>
            )}
          </div>
          {when === "on" && error?.fieldErrors.offset_days ? (
            <p role="alert" className="text-danger text-xs">
              {error.fieldErrors.offset_days}
            </p>
          ) : null}
          <Field id={`step-subject-${id}`} label="Assunto" {...err("subject")}>
            {(c) => (
              <Input
                {...c}
                name="subject"
                maxLength={120}
                autoComplete="off"
                defaultValue={item?.subject}
              />
            )}
          </Field>
          <Field
            id={`step-message-${id}`}
            label="Mensagem"
            hint="Depois do texto, o sistema põe a lista de parcelas com o valor de hoje e o aviso para desconsiderar se já pagou."
            {...err("message")}
          >
            {(c) => (
              <textarea
                {...c}
                name="message"
                rows={4}
                maxLength={1000}
                defaultValue={item?.message}
                className="border-text-muted/75 bg-surface rounded-md border px-3 py-2 text-sm"
              />
            )}
          </Field>
          <label className="flex min-h-11 items-center gap-2 text-sm">
            <input
              type="checkbox"
              name="active"
              className="size-4"
              defaultChecked={item?.is_active ?? false}
            />
            Ativa: a mensagem sai sozinha para as famílias
          </label>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => toggle(false)}>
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

function DeleteStep({ item }: { item: DunningStep }) {
  const { run, pending, error, setError } = useAction();
  const [open, setOpen] = useState(false);

  async function confirm() {
    const result = await run(() => bff("DELETE", `finance/dunning/steps/${item.id}`));
    if (result.ok) setOpen(false);
  }

  return (
    <>
      <Button
        variant="ghost"
        size="sm"
        aria-label={`Excluir a etapa ${offsetLabel(item.offset_days)}`}
        title="Excluir"
        onClick={() => setOpen(true)}
      >
        <Trash2 aria-hidden="true" />
      </Button>
      <ConfirmDialog
        open={open}
        onOpenChange={(value) => {
          setOpen(value);
          setError(null);
        }}
        title="Excluir etapa"
        consequence="A mensagem deixa de ser enviada. O histórico do que já saiu continua guardado."
        confirmLabel="Excluir"
        cancelLabel="Voltar"
        destructive
        loading={pending}
        onConfirm={() => void confirm()}
      >
        {error ? (
          <InlineAlert tone="danger" title="Não foi possível excluir">
            {error.detail}
          </InlineAlert>
        ) : null}
      </ConfirmDialog>
    </>
  );
}

function Suggested() {
  const { run, pending, error } = useAction();
  return (
    <div className="flex flex-col items-center gap-3">
      <div className="flex flex-wrap justify-center gap-2">
        <Button
          loading={pending}
          onClick={() => void run(() => bff("POST", "finance/dunning/suggested"))}
        >
          Usar a régua sugerida
        </Button>
        <StepDialog />
      </div>
      {error ? (
        <span role="alert" className="text-danger text-sm">
          {error.detail}
        </span>
      ) : null}
    </div>
  );
}

/** Etapas da régua de cobrança (HU-FIN-005, RN-FIN-009). */
export function DunningSteps({ items }: { items: DunningStep[] }) {
  if (items.length === 0)
    return (
      <EmptyState
        icon={BellRing}
        title="Nenhum lembrete configurado"
        description="A régua sugerida avisa 3 dias antes, no dia e 5 dias depois do vencimento. Ela começa desligada, para você conferir os textos."
        action={<Suggested />}
      />
    );
  return (
    <div className="flex flex-col gap-4">
      {items.length < MAX_DUNNING_STEPS ? (
        <div className="self-end">
          <StepDialog />
        </div>
      ) : null}
      <Table caption="Etapas da régua">
        <THead>
          <tr>
            <Th>Quando</Th>
            <Th>Mensagem</Th>
            <Th>Situação</Th>
            <Th>Ações</Th>
          </tr>
        </THead>
        <TBody>
          {items.map((step) => (
            <tr key={step.id}>
              <Td className="min-w-40 font-medium">{offsetLabel(step.offset_days)}</Td>
              <Td className="min-w-56">
                {step.subject}
                <span className="text-text-muted block text-xs">{step.message}</span>
              </Td>
              <Td>
                <StatusBadge tone={step.is_active ? "success" : "neutral"}>
                  {step.is_active ? "Ativa" : "Desligada"}
                </StatusBadge>
              </Td>
              <Td>
                <div className="flex gap-1">
                  <StepDialog key={JSON.stringify(step)} item={step} />
                  <DeleteStep item={step} />
                </div>
              </Td>
            </tr>
          ))}
        </TBody>
      </Table>
    </div>
  );
}
