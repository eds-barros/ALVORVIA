"use client";

import { Banknote, Undo2 } from "lucide-react";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import {
  installmentLabel,
  PAYMENT_METHODS,
  sentence,
  type Installment,
  type PaymentQuote,
} from "@/lib/finance";
import { formatDate, formatMoney, todayIso } from "@/lib/format";

/** Registra o pagamento integral da parcela (T-153, HU-FIN-004). O valor vem do servidor. */
export function PaymentButton({ item }: { item: Installment }) {
  const { run, pending, error, setError } = useAction();
  const [open, setOpen] = useState(false);
  const [paidOn, setPaidOn] = useState("");
  const [method, setMethod] = useState("");
  const [waive, setWaive] = useState(false);
  const [note, setNote] = useState("");
  const [quote, setQuote] = useState<{ on: string; data: PaymentQuote } | null>(null);
  const [quoteError, setQuoteError] = useState("");
  const [attempt, setAttempt] = useState(0);
  const err = (name: string) => {
    const message = error?.fieldErrors[name];
    return message ? { error: message } : {};
  };

  useEffect(() => {
    if (!open || !paidOn) return;
    let alive = true;
    void bff<PaymentQuote>("GET", `finance/installments/${item.id}/quote?on=${paidOn}`).then(
      (result) => {
        if (!alive) return;
        if (result.ok) setQuote({ on: paidOn, data: result.data });
        setQuoteError(result.ok ? "" : result.error.detail);
      },
    );
    return () => {
      alive = false;
    };
  }, [open, paidOn, item.id, attempt]);

  function toggle(value: boolean) {
    setOpen(value);
    if (!value) return;
    setError(null);
    setQuote(null);
    setQuoteError("");
    setPaidOn(todayIso());
    setMethod("");
    setWaive(false);
    setNote("");
  }

  const due = quote?.on === paidOn ? quote.data : null;
  const charges = due ? Number(due.fee) + Number(due.interest) : 0;
  const isWaived = waive && charges > 0;
  const total = due ? (isWaived ? due.net : due.total) : null;

  async function confirm() {
    const result = await run(() =>
      bff("POST", `finance/installments/${item.id}/payment`, {
        paid_on: paidOn,
        method,
        expected_total: total,
        waive_charges: isWaived,
        note,
      }),
    );
    if (result.ok) setOpen(false);
    // O valor pode ter mudado enquanto a janela estava aberta.
    else setAttempt((n) => n + 1);
  }

  const lines: [string, string][] = due
    ? ([
        ["Parcela", due.net],
        ["Desconto de pontualidade", Number(due.punctuality) ? `-${due.punctuality}` : ""],
        ["Multa", !isWaived && Number(due.fee) ? due.fee : ""],
        ["Juros", !isWaived && Number(due.interest) ? due.interest : ""],
      ].filter(([, value]) => value) as [string, string][])
    : [];

  return (
    <>
      <Button
        variant="ghost"
        size="sm"
        aria-label={`Registrar pagamento da ${installmentLabel(item)} de ${item.student_name}`}
        title="Registrar pagamento"
        onClick={() => toggle(true)}
      >
        <Banknote aria-hidden="true" />
      </Button>
      <ConfirmDialog
        open={open}
        onOpenChange={toggle}
        title="Registrar pagamento"
        consequence={`${sentence(installmentLabel(item))} de ${item.student_name}, com vencimento em ${formatDate(item.due_date)}. Só o pagamento integral pode ser registrado.`}
        confirmLabel="Registrar"
        cancelLabel="Voltar"
        loading={pending}
        confirmDisabled={!total || !method || (isWaived && !note.trim())}
        onConfirm={() => void confirm()}
      >
        <div className="flex flex-col gap-4">
          {error || quoteError ? (
            <InlineAlert tone="danger" title="Não foi possível continuar">
              {error?.detail ?? quoteError}
            </InlineAlert>
          ) : null}
          <div className="grid gap-4 sm:grid-cols-2">
            <Field id="payment-date" label="Data do pagamento" {...err("paid_on")}>
              {(c) => (
                <Input
                  {...c}
                  type="date"
                  value={paidOn}
                  max={todayIso()}
                  onChange={(e) => setPaidOn(e.target.value)}
                />
              )}
            </Field>
            <Field id="payment-method" label="Forma" {...err("method")}>
              {(c) => (
                <Select {...c} value={method} onChange={(e) => setMethod(e.target.value)}>
                  <option value="">Selecione</option>
                  {PAYMENT_METHODS.map((m) => (
                    <option key={m.value} value={m.value}>
                      {m.label}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
          </div>
          <dl aria-live="polite" className="border-border rounded-md border p-3 text-sm">
            {lines.map(([label, value]) => (
              <div key={label} className="flex justify-between gap-4">
                <dt className="text-text-muted">{label}</dt>
                <dd className="tabular-nums">{formatMoney(value)}</dd>
              </div>
            ))}
            <div className="flex justify-between gap-4 font-semibold">
              <dt>Total</dt>
              <dd className="tabular-nums">{total ? formatMoney(total) : "Calculando…"}</dd>
            </div>
          </dl>
          {charges > 0 ? (
            <label className="flex min-h-11 items-center gap-2 text-sm">
              <input
                type="checkbox"
                className="size-4"
                checked={waive}
                onChange={(e) => setWaive(e.target.checked)}
              />
              Dispensar multa e juros
            </label>
          ) : null}
          <Field
            id="payment-note"
            label={isWaived ? "Motivo da dispensa" : "Observação"}
            optional={!isWaived}
            {...err("reason")}
          >
            {(c) => (
              <Input
                {...c}
                value={note}
                maxLength={1000}
                autoComplete="off"
                onChange={(e) => setNote(e.target.value)}
              />
            )}
          </Field>
        </div>
      </ConfirmDialog>
    </>
  );
}

/** Estorna o pagamento, com motivo (RN-FIN-007). */
export function ReversalButton({ item }: { item: Installment }) {
  const { run, pending, error, setError } = useAction();
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("");

  function toggle(value: boolean) {
    setOpen(value);
    setError(null);
    setReason("");
  }

  async function confirm() {
    const result = await run(() =>
      bff("POST", `finance/installments/${item.id}/reversal`, { reason }),
    );
    if (result.ok) setOpen(false);
  }

  return (
    <>
      <Button
        variant="ghost"
        size="sm"
        aria-label={`Estornar o pagamento da ${installmentLabel(item)} de ${item.student_name}`}
        title="Estornar o pagamento"
        onClick={() => toggle(true)}
      >
        <Undo2 aria-hidden="true" />
      </Button>
      <ConfirmDialog
        open={open}
        onOpenChange={toggle}
        title="Estornar o pagamento"
        consequence={`O pagamento de ${formatMoney(item.paid_amount)}, de ${formatDate(item.paid_on)}, é anulado por um lançamento contrário. ${
          item.needs_review
            ? "A parcela é ajustada conforme a movimentação da matrícula."
            : "A parcela volta a ficar em aberto."
        } O sistema não devolve o dinheiro.`}
        confirmLabel="Estornar"
        cancelLabel="Voltar"
        destructive
        loading={pending}
        confirmDisabled={!reason.trim()}
        onConfirm={() => void confirm()}
      >
        <div className="flex flex-col gap-4">
          {error ? (
            <InlineAlert tone="danger" title="Não foi possível estornar">
              {error.detail}
            </InlineAlert>
          ) : null}
          <Field id="reversal-reason" label="Motivo">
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
    </>
  );
}
