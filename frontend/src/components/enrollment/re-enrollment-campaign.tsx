"use client";

import { Pencil, Plus } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import type { PeriodChoice } from "@/components/enrollment/enrollment-form";
import { Button } from "@/components/ui/button";
import {
  ConfirmDialog,
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import type { components } from "@/lib/api/schema";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";

type Campaign = components["schemas"]["Campaign"];

const PATH = "enrollment/re-enrollment-campaigns";

export interface CampaignPeriod extends PeriodChoice {
  start_date: string;
  closed: boolean;
}

/** Abre a campanha ou altera a janela dela (T-123). Unidade e períodos não mudam depois. */
export function CampaignDialog({
  units,
  periods,
  today,
  initial,
}: {
  units: { id: string; name: string }[];
  periods: CampaignPeriod[];
  today: string;
  initial?: Campaign;
}) {
  const router = useRouter();
  const { run, pending, error, setError } = useAction();
  const [open, setOpen] = useState(false);
  const [unitId, setUnitId] = useState(units[0]?.id ?? "");
  const [fromId, setFromId] = useState("");
  const own = periods.filter((p) => p.unit_id === unitId);
  const from = own.find((p) => p.id === fromId);
  const targets = own.filter((p) => !p.closed && from && p.start_date > from.start_date);
  const err = (name: string) => {
    const message = error?.fieldErrors[name];
    return message ? { error: message } : {};
  };

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const dates = {
      opens_on: String(form.get("opens_on") ?? ""),
      closes_on: String(form.get("closes_on") ?? ""),
    };
    const result = await run<Campaign>(() =>
      initial
        ? bff("PUT", `${PATH}/${initial.id}`, dates)
        : bff("POST", PATH, {
            ...dates,
            unit_id: unitId,
            from_period_id: fromId,
            to_period_id: String(form.get("to_period_id") ?? ""),
          }),
    );
    if (!result.ok) return;
    setOpen(false);
    if (!initial) router.push(`/app/matriculas/rematricula/${result.data.id}`);
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(value) => {
        setOpen(value);
        setError(null);
      }}
    >
      <Button variant={initial ? "secondary" : "primary"} onClick={() => setOpen(true)}>
        {initial ? <Pencil aria-hidden="true" /> : <Plus aria-hidden="true" />}
        {initial ? "Alterar prazo" : "Nova campanha"}
      </Button>
      <DialogContent>
        <DialogTitle>{initial ? "Alterar prazo" : "Nova campanha de rematrícula"}</DialogTitle>
        <DialogDescription>
          Durante o prazo, os responsáveis financeiros pedem a rematrícula pelo portal.
        </DialogDescription>
        <form onSubmit={submit} noValidate className="grid gap-4 sm:grid-cols-2">
          {error ? (
            <div className="sm:col-span-2">
              <InlineAlert tone="danger" title="Não foi possível salvar">
                {error.detail}
              </InlineAlert>
            </div>
          ) : null}
          {initial ? null : (
            <>
              <Field id="campaign-unit" label="Unidade" className="sm:col-span-2">
                {(c) => (
                  <Select
                    {...c}
                    value={unitId}
                    onChange={(e) => {
                      setUnitId(e.target.value);
                      setFromId("");
                    }}
                  >
                    {units.map((u) => (
                      <option key={u.id} value={u.id}>
                        {u.name}
                      </option>
                    ))}
                  </Select>
                )}
              </Field>
              <Field id="campaign-from" label="Alunos do período" {...err("from_period_id")}>
                {(c) => (
                  <Select {...c} value={fromId} onChange={(e) => setFromId(e.target.value)}>
                    <option value="">Selecione</option>
                    {own.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name}
                      </option>
                    ))}
                  </Select>
                )}
              </Field>
              <Field id="campaign-to" label="Rematricular para" {...err("to_period_id")}>
                {(c) => (
                  <Select {...c} name="to_period_id" defaultValue="">
                    <option value="">
                      {from && targets.length === 0
                        ? "Nenhum período seguinte aberto"
                        : "Selecione"}
                    </option>
                    {targets.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name}
                      </option>
                    ))}
                  </Select>
                )}
              </Field>
            </>
          )}
          <Field id="campaign-opens" label="Abre em" {...err("opens_on")}>
            {(c) => (
              <Input {...c} type="date" name="opens_on" defaultValue={initial?.opens_on ?? today} />
            )}
          </Field>
          <Field id="campaign-closes" label="Encerra em" {...err("closes_on")}>
            {(c) => (
              <Input {...c} type="date" name="closes_on" defaultValue={initial?.closes_on ?? ""} />
            )}
          </Field>
          <div className="flex justify-end gap-2 sm:col-span-2">
            <Button type="button" variant="secondary" onClick={() => setOpen(false)}>
              Cancelar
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

export function CloseCampaignButton({ id }: { id: string }) {
  const { run, pending, error, setError } = useAction();
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button variant="secondary" onClick={() => setOpen(true)}>
        Encerrar campanha
      </Button>
      <ConfirmDialog
        open={open}
        onOpenChange={(value) => {
          setOpen(value);
          setError(null);
        }}
        title="Encerrar a campanha?"
        consequence={
          error
            ? error.detail
            : "Os responsáveis deixam de pedir a rematrícula pelo portal. Os pedidos já feitos continuam. Esta campanha não pode ser reaberta."
        }
        confirmLabel="Encerrar"
        destructive
        loading={pending}
        onConfirm={async () => {
          const result = await run(() => bff("POST", `${PATH}/${id}/close`));
          if (result.ok) setOpen(false);
        }}
      />
    </>
  );
}
