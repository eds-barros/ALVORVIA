"use client";

import { Banknote, Check, Undo2, X, XCircle } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { moneyInput, PAYMENT_METHODS } from "@/lib/finance";
import { formatDate, formatMoney, todayIso } from "@/lib/format";
import { payableLabel, type Payable } from "@/lib/payables";

/** Registra o pagamento já feito no banco. O sistema não movimenta dinheiro. */
function PayButton({ item }: { item: Payable }) {
  const { run, pending, error, setError } = useAction();
  const [open, setOpen] = useState(false);
  const [paidOn, setPaidOn] = useState("");
  const [method, setMethod] = useState("");
  const [discount, setDiscount] = useState("");
  const [charges, setCharges] = useState("");
  const [note, setNote] = useState("");
  const total =
    Number(item.amount) - Number(moneyInput(discount) || 0) + Number(moneyInput(charges) || 0);
  const err = (name: string) => {
    const message = error?.fieldErrors[name];
    return message ? { error: message } : {};
  };

  function toggle(value: boolean) {
    setOpen(value);
    setError(null);
    setPaidOn(todayIso());
    setMethod("");
    setDiscount("");
    setCharges("");
    setNote("");
  }

  async function confirm() {
    const result = await run(() =>
      bff("POST", `finance/payables/${item.id}/payment`, {
        paid_on: paidOn,
        method,
        expected_amount: item.amount,
        discount_amount: moneyInput(discount) || "0",
        charges_amount: moneyInput(charges) || "0",
        note,
      }),
    );
    if (result.ok) setOpen(false);
  }

  return (
    <>
      <Button
        variant="ghost"
        size="sm"
        aria-label={`Registrar pagamento: ${payableLabel(item)}`}
        title="Registrar pagamento"
        onClick={() => toggle(true)}
      >
        <Banknote aria-hidden="true" />
      </Button>
      <ConfirmDialog
        open={open}
        onOpenChange={toggle}
        title="Registrar pagamento"
        consequence={`${payableLabel(item)}, com vencimento em ${formatDate(item.due_date)}. Registre depois de pagar no banco: o sistema não envia dinheiro.`}
        confirmLabel="Registrar"
        cancelLabel="Voltar"
        loading={pending}
        confirmDisabled={!paidOn || !method || !(total > 0)}
        onConfirm={() => void confirm()}
      >
        <div className="flex flex-col gap-4">
          {error ? (
            <InlineAlert tone="danger" title="O pagamento não foi registrado">
              {error.detail}
            </InlineAlert>
          ) : null}
          <div className="grid gap-4 sm:grid-cols-2">
            <Field id="payable-paid-on" label="Data do pagamento" {...err("paid_on")}>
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
            <Field id="payable-method" label="Forma" {...err("method")}>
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
            <Field id="payable-discount" label="Desconto (R$)" optional {...err("discount_amount")}>
              {(c) => (
                <Input
                  {...c}
                  inputMode="decimal"
                  autoComplete="off"
                  value={discount}
                  onChange={(e) => setDiscount(e.target.value)}
                />
              )}
            </Field>
            <Field
              id="payable-charges"
              label="Multa e juros (R$)"
              optional
              {...err("charges_amount")}
            >
              {(c) => (
                <Input
                  {...c}
                  inputMode="decimal"
                  autoComplete="off"
                  value={charges}
                  onChange={(e) => setCharges(e.target.value)}
                />
              )}
            </Field>
          </div>
          <p
            aria-live="polite"
            className="border-border flex justify-between gap-4 rounded-md border p-3 text-sm font-semibold"
          >
            <span>Total pago</span>
            <span className="tabular-nums">{formatMoney(total)}</span>
          </p>
          <Field id="payable-note" label="Observação" optional {...err("note")}>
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

type Step = "reject" | "cancel" | "reversal";

/** Ações de uma conta: decidir, pagar, estornar e cancelar. */
export function PayableActions({ item }: { item: Payable }) {
  const { run, pending, error, setError } = useAction();
  const [step, setStep] = useState<Step | null>(null);
  const [isApproving, setIsApproving] = useState(false);
  const [reason, setReason] = useState("");
  const [withNext, setWithNext] = useState(false);
  const label = payableLabel(item);
  const total = item.series_total ?? item.amount;
  const isSeries = item.series_count > 1;
  const reach = isSeries
    ? ` A decisão vale para as contas pendentes deste lançamento, que soma ${formatMoney(total)}.`
    : "";
  const TEXT = {
    reject: {
      title: "Recusar a conta",
      consequence: `${label}, de ${formatMoney(item.amount)}, não poderá ser paga. O Financeiro vê o motivo e pode corrigir.${reach}`,
      confirm: "Recusar",
    },
    cancel: {
      title: "Cancelar a conta",
      consequence: `${label}, de ${formatMoney(item.amount)}, deixa de ser devida. Não é possível desfazer.`,
      confirm: "Cancelar a conta",
    },
    reversal: {
      title: "Estornar o pagamento",
      consequence: `O pagamento de ${formatMoney(item.paid_amount)}, de ${formatDate(item.paid_on)}, é anulado por um lançamento contrário e a conta volta a ficar em aberto. O sistema não recupera o dinheiro.`,
      confirm: "Estornar",
    },
  } as const;
  const text = TEXT[step ?? "cancel"];

  function open(next: Step | null) {
    setStep(next);
    setError(null);
    setReason("");
    setWithNext(false);
  }

  async function confirm() {
    const call = {
      reject: ["decision", { approve: false, expected_total: total, reason }],
      cancel: ["cancel", { reason, include_next: withNext }],
      reversal: ["reversal", { reason }],
    } as const;
    const [path, body] = call[step!];
    const result = await run(() => bff("POST", `finance/payables/${item.id}/${path}`, body));
    if (result.ok) setStep(null);
  }

  async function approve() {
    const result = await run(() =>
      bff("POST", `finance/payables/${item.id}/decision`, { approve: true, expected_total: total }),
    );
    if (result.ok) setIsApproving(false);
  }

  const failure = error ? (
    <InlineAlert tone="danger" title="Não foi possível concluir">
      {error.detail}
    </InlineAlert>
  ) : null;

  return (
    <>
      {item.can_decide ? (
        <>
          <Button
            size="sm"
            aria-label={`Aprovar ${label}`}
            onClick={() => {
              setError(null);
              setIsApproving(true);
            }}
          >
            <Check aria-hidden="true" />
            Aprovar
          </Button>
          <Button
            size="sm"
            variant="secondary"
            aria-label={`Recusar ${label}`}
            onClick={() => open("reject")}
          >
            <X aria-hidden="true" />
            Recusar
          </Button>
        </>
      ) : null}
      {item.can_pay ? <PayButton item={item} /> : null}
      {item.can_reverse ? (
        <Button
          variant="ghost"
          size="sm"
          aria-label={`Estornar o pagamento: ${label}`}
          title="Estornar o pagamento"
          onClick={() => open("reversal")}
        >
          <Undo2 aria-hidden="true" />
        </Button>
      ) : null}
      {item.can_edit ? (
        <Button
          variant="ghost"
          size="sm"
          aria-label={`Cancelar ${label}`}
          title="Cancelar a conta"
          onClick={() => open("cancel")}
        >
          <XCircle aria-hidden="true" />
        </Button>
      ) : null}
      <ConfirmDialog
        open={isApproving}
        onOpenChange={setIsApproving}
        title="Aprovar a conta"
        consequence={`${label}, de ${formatMoney(item.amount)}. Depois da aprovação, o Financeiro pode pagar.${reach}`}
        confirmLabel="Aprovar"
        cancelLabel="Voltar"
        loading={pending}
        onConfirm={() => void approve()}
      >
        {failure}
      </ConfirmDialog>
      <ConfirmDialog
        open={step !== null}
        onOpenChange={(value) => (value ? null : open(null))}
        title={text.title}
        consequence={text.consequence}
        confirmLabel={text.confirm}
        cancelLabel="Voltar"
        destructive
        loading={pending}
        confirmDisabled={!reason.trim()}
        onConfirm={() => void confirm()}
      >
        <div className="flex flex-col gap-4">
          {failure}
          <Field id="payable-reason" label="Motivo">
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
          {step === "cancel" && item.sequence < item.series_count ? (
            <label className="flex min-h-11 items-center gap-2 text-sm">
              <input
                type="checkbox"
                className="size-4"
                checked={withNext}
                onChange={(e) => setWithNext(e.target.checked)}
              />
              Cancelar também as contas seguintes deste lançamento
            </label>
          ) : null}
        </div>
      </ConfirmDialog>
    </>
  );
}
