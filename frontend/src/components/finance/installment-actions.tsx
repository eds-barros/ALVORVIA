"use client";

import { CalendarDays, XCircle } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import type { Installment } from "@/lib/finance";
import { formatDate, formatMoney, todayIso } from "@/lib/format";

type Action = "due-date" | "cancel";

/** Muda o vencimento ou cancela uma parcela em aberto, com motivo. */
export function InstallmentActions({ item }: { item: Installment }) {
  const { run, pending, error, setError } = useAction();
  const [action, setAction] = useState<Action | null>(null);
  const [date, setDate] = useState("");
  const [reason, setReason] = useState("");
  const label = `parcela ${item.sequence} de ${item.student_name}`;
  const isDate = action === "due-date";
  const err = (name: string) => {
    const message = error?.fieldErrors[name];
    return message ? { error: message } : {};
  };

  function open(next: Action | null) {
    setAction(next);
    setError(null);
    setReason("");
    const today = todayIso();
    setDate(item.due_date > today ? item.due_date : today);
  }

  async function confirm() {
    const body = isDate ? { due_date: date, reason } : { reason };
    const result = await run(() => bff("POST", `finance/installments/${item.id}/${action}`, body));
    if (result.ok) setAction(null);
  }

  return (
    <div className="flex gap-1">
      <Button
        variant="ghost"
        size="sm"
        aria-label={`Mudar o vencimento da ${label}`}
        title="Mudar o vencimento"
        onClick={() => open("due-date")}
      >
        <CalendarDays aria-hidden="true" />
      </Button>
      <Button
        variant="ghost"
        size="sm"
        aria-label={`Cancelar a ${label}`}
        title="Cancelar a parcela"
        onClick={() => open("cancel")}
      >
        <XCircle aria-hidden="true" />
      </Button>
      <ConfirmDialog
        open={action !== null}
        onOpenChange={(value) => (value ? null : open(null))}
        title={isDate ? "Mudar o vencimento" : "Cancelar a parcela"}
        consequence={
          isDate
            ? `Parcela ${item.sequence} de ${item.student_name}, com vencimento em ${formatDate(item.due_date)}.`
            : `A parcela ${item.sequence} de ${item.student_name}, de ${formatMoney(item.amount)}, deixa de ser cobrada. Não é possível desfazer.`
        }
        confirmLabel={isDate ? "Salvar" : "Cancelar a parcela"}
        cancelLabel="Voltar"
        destructive={!isDate}
        loading={pending}
        confirmDisabled={!reason.trim() || (isDate && !date)}
        onConfirm={() => void confirm()}
      >
        <div className="flex flex-col gap-4">
          {error ? (
            <InlineAlert tone="danger" title="Não foi possível concluir">
              {error.detail}
            </InlineAlert>
          ) : null}
          {isDate ? (
            <Field id="installment-date" label="Novo vencimento" {...err("due_date")}>
              {(c) => (
                <Input
                  {...c}
                  type="date"
                  value={date}
                  min={todayIso()}
                  onChange={(e) => setDate(e.target.value)}
                />
              )}
            </Field>
          ) : null}
          <Field id="installment-reason" label="Motivo" {...err("reason")}>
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
        </div>
      </ConfirmDialog>
    </div>
  );
}
