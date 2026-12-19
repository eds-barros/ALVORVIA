"use client";

import { useState, type FormEvent } from "react";

import { optionalError } from "@/components/access/invite-user-dialog";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";

/** T-052: registro manual de fatura da assinatura (RF-PLT-010, R1). */
export function CreateInvoiceForm({ tenantId }: { tenantId: string }) {
  const { run, pending, error } = useAction();

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const month = String(data.get("reference_month") ?? "");
    const result = await run(() =>
      bff("POST", `platform/tenants/${tenantId}/invoices`, {
        reference_month: month ? `${month}-01` : "",
        amount: String(data.get("amount") ?? "").replace(",", "."),
        active_students_snapshot: Number(data.get("active_students_snapshot") ?? 0),
        due_date: String(data.get("due_date") ?? ""),
        notes: String(data.get("notes") ?? "").trim(),
      }),
    );
    if (result.ok) form.reset();
  }

  const fieldError = (name: string) => optionalError(error?.fieldErrors[name]);

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
      {error && Object.keys(error.fieldErrors).length === 0 ? (
        <InlineAlert tone="danger" title="Não foi possível registrar a fatura">
          {error.detail}
        </InlineAlert>
      ) : null}
      <div className="grid gap-4 sm:grid-cols-4">
        <Field id="reference_month" label="Mês de referência" {...fieldError("reference_month")}>
          {(control) => <Input {...control} name="reference_month" type="month" />}
        </Field>
        <Field id="amount" label="Valor (R$)" {...fieldError("amount")}>
          {(control) => <Input {...control} name="amount" inputMode="decimal" />}
        </Field>
        <Field
          id="active_students_snapshot"
          label="Alunos ativos"
          {...fieldError("active_students_snapshot")}
        >
          {(control) => (
            <Input {...control} name="active_students_snapshot" type="number" min={0} />
          )}
        </Field>
        <Field id="due_date" label="Vencimento" {...fieldError("due_date")}>
          {(control) => <Input {...control} name="due_date" type="date" />}
        </Field>
        <Field id="notes" label="Observações" optional className="sm:col-span-4">
          {(control) => <Input {...control} name="notes" />}
        </Field>
      </div>
      <Button type="submit" loading={pending} className="self-start">
        Registrar fatura
      </Button>
    </form>
  );
}

export function InvoiceStatusButtons({
  tenantId,
  invoiceId,
}: {
  tenantId: string;
  invoiceId: string;
}) {
  const [target, setTarget] = useState<"paid" | "cancelled" | null>(null);
  const { run, pending, error } = useAction();

  async function confirm() {
    if (!target) return;
    const result = await run(() =>
      bff("POST", `platform/tenants/${tenantId}/invoices/${invoiceId}/status`, { status: target }),
    );
    if (result.ok) setTarget(null);
  }

  return (
    <div className="flex gap-2">
      <Button size="sm" variant="secondary" onClick={() => setTarget("paid")}>
        Registrar pagamento
      </Button>
      <Button size="sm" variant="ghost" onClick={() => setTarget("cancelled")}>
        Cancelar
      </Button>
      <ConfirmDialog
        open={target !== null}
        onOpenChange={(open) => (open ? null : setTarget(null))}
        title={target === "paid" ? "Registrar o pagamento?" : "Cancelar a fatura?"}
        consequence={
          error?.detail ??
          (target === "paid"
            ? "A fatura fica como paga na data de hoje."
            : "A fatura deixa de ser cobrada. Não pode ser desfeito.")
        }
        confirmLabel={target === "paid" ? "Registrar pagamento" : "Cancelar fatura"}
        destructive={target === "cancelled"}
        loading={pending}
        onConfirm={() => void confirm()}
      />
    </div>
  );
}
