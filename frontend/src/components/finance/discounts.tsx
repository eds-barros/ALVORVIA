"use client";

import { BadgePercent, Check, X } from "lucide-react";
import Link from "next/link";
import { useState, type FormEvent } from "react";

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
import { StatusBadge } from "@/components/ui/status-badge";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import {
  formatPercent,
  grantPeriod,
  grantStatus,
  moneyField,
  moneyInput,
  type DiscountGrant,
  type DiscountType,
} from "@/lib/finance";
import { formatDateTime, todayIso } from "@/lib/format";

const month = (value: string) => (value ? `${value}-01` : null);

/** Concede bolsa ou desconto à matrícula (T-154, HU-MAT-006). */
export function DiscountDialog({
  enrollmentId,
  types,
  limit,
}: {
  enrollmentId: string;
  types: DiscountType[];
  limit: string;
}) {
  const { run, pending, error, setError } = useAction();
  const [open, setOpen] = useState(false);
  const [typeId, setTypeId] = useState("");
  const [percent, setPercent] = useState("");
  const err = (name: string) => {
    const message = error?.fieldErrors[name];
    return message ? { error: message } : {};
  };

  function toggle(value: boolean) {
    setOpen(value);
    setError(null);
    setTypeId("");
    setPercent("");
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const text = (name: string) => String(form.get(name) ?? "").trim();
    const result = await run(() =>
      bff("POST", `finance/enrollments/${enrollmentId}/discounts`, {
        discount_type_id: typeId,
        percent: moneyInput(percent),
        start_month: month(text("start")),
        end_month: month(text("end")),
        reason: text("reason"),
      }),
    );
    if (result.ok) setOpen(false);
  }

  return (
    <Dialog open={open} onOpenChange={toggle}>
      <Button variant="secondary" size="sm" onClick={() => toggle(true)}>
        <BadgePercent aria-hidden="true" />
        Conceder desconto
      </Button>
      <DialogContent className="max-h-[calc(100dvh-2rem)] overflow-y-auto">
        <DialogTitle>Conceder bolsa ou desconto</DialogTitle>
        <DialogDescription>
          Se os descontos da matrícula passarem de {formatPercent(limit)}, a Direção precisa aprovar
          antes de valer. Parcelas já pagas não mudam.
        </DialogDescription>
        <form onSubmit={submit} noValidate className="flex flex-col gap-4">
          {error ? (
            <InlineAlert tone="danger" title="Não foi possível conceder">
              {error.detail}
            </InlineAlert>
          ) : null}
          {types.length === 0 ? (
            <InlineAlert tone="info" title="Nenhum tipo de desconto">
              Cadastre um em Financeiro, Descontos, Tipos.
            </InlineAlert>
          ) : null}
          <div className="grid gap-4 sm:grid-cols-2">
            <Field id="discount-type" label="Tipo" {...err("discount_type_id")}>
              {(c) => (
                <Select
                  {...c}
                  value={typeId}
                  onChange={(e) => {
                    setTypeId(e.target.value);
                    const type = types.find((t) => t.id === e.target.value);
                    if (type) setPercent(moneyField(String(Number(type.default_percent))));
                  }}
                >
                  <option value="">Selecione</option>
                  {types.map((t) => (
                    <option key={t.id} value={t.id}>
                      {t.name}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
            <Field id="discount-percent" label="Percentual (%)" {...err("percent")}>
              {(c) => (
                <Input
                  {...c}
                  inputMode="decimal"
                  autoComplete="off"
                  value={percent}
                  onChange={(e) => setPercent(e.target.value)}
                />
              )}
            </Field>
            <Field id="discount-start" label="Do mês" optional {...err("start_month")}>
              {(c) => <Input {...c} name="start" type="month" />}
            </Field>
            <Field id="discount-end" label="Até o mês" optional {...err("end_month")}>
              {(c) => <Input {...c} name="end" type="month" />}
            </Field>
          </div>
          <Field id="discount-reason" label="Justificativa" {...err("reason")}>
            {(c) => <Input {...c} name="reason" maxLength={1000} autoComplete="off" />}
          </Field>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => toggle(false)}>
              Voltar
            </Button>
            <Button type="submit" loading={pending} disabled={!typeId || !percent}>
              Conceder
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

type Step = { grant: DiscountGrant; kind: "reject" | "revoke" };

/** Descontos concedidos, com decisão da Direção e encerramento. `showStudent`: lista geral. */
export function DiscountList({
  items,
  showStudent = false,
  linkEnrollment = false,
}: {
  items: DiscountGrant[];
  showStudent?: boolean;
  linkEnrollment?: boolean;
}) {
  const { run, pending, error, setError } = useAction();
  const [step, setStep] = useState<Step | null>(null);
  const [reason, setReason] = useState("");
  const [from, setFrom] = useState("");
  const isRevoke = step?.kind === "revoke";

  function open(next: Step | null) {
    setStep(next);
    setError(null);
    setReason("");
    setFrom(todayIso().slice(0, 7));
  }

  async function confirm() {
    const { grant } = step!;
    const result = await run(() =>
      isRevoke
        ? bff("POST", `finance/discounts/${grant.id}/revoke`, { from_month: `${from}-01`, reason })
        : bff("POST", `finance/discounts/${grant.id}/decision`, { approve: false, reason }),
    );
    if (result.ok) setStep(null);
  }

  return (
    <div className="flex flex-col gap-3">
      {error && !step ? (
        <InlineAlert tone="danger" title="Não foi possível concluir">
          {error.detail}
        </InlineAlert>
      ) : null}
      <ul aria-label="Bolsas e descontos" className="divide-border flex flex-col divide-y">
        {items.map((g) => {
          const status = grantStatus(g.status);
          return (
            <li key={g.id} className="flex flex-wrap items-start justify-between gap-3 py-3">
              <div className="min-w-0 text-sm">
                {showStudent ? (
                  <p className="font-medium">
                    {linkEnrollment ? (
                      <Link
                        href={`/app/matriculas/${g.enrollment_id}`}
                        className="text-link underline-offset-2 hover:underline"
                      >
                        {g.student_name}
                      </Link>
                    ) : (
                      g.student_name
                    )}{" "}
                    <span className="text-text-muted text-xs font-normal">
                      RA {g.registration_number} · {g.unit_name}
                    </span>
                  </p>
                ) : null}
                <p className="flex flex-wrap items-center gap-2 font-medium">
                  {g.type_name} de {formatPercent(g.percent)}
                  <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
                </p>
                <p>
                  {grantPeriod(g)}
                  {g.total_percent && g.total_percent !== g.percent
                    ? ` · Com ele, os descontos da matrícula chegam a ${formatPercent(g.total_percent)}`
                    : ""}
                </p>
                <p className="text-text-muted">
                  Pedido por {g.requested_by_name} em {formatDateTime(g.created_at)} · {g.reason}
                </p>
                {g.decision_reason ? (
                  <p className="text-text-muted">
                    {status.label}: {g.decision_reason}
                  </p>
                ) : null}
              </div>
              <div className="flex gap-2">
                {g.can_decide ? (
                  <>
                    <Button
                      size="sm"
                      loading={pending}
                      onClick={() =>
                        void run(() =>
                          bff("POST", `finance/discounts/${g.id}/decision`, { approve: true }),
                        )
                      }
                    >
                      <Check aria-hidden="true" />
                      Aprovar
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => open({ grant: g, kind: "reject" })}
                    >
                      <X aria-hidden="true" />
                      Recusar
                    </Button>
                  </>
                ) : null}
                {g.can_revoke ? (
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => open({ grant: g, kind: "revoke" })}
                  >
                    Encerrar
                  </Button>
                ) : null}
              </div>
            </li>
          );
        })}
      </ul>
      <ConfirmDialog
        open={step !== null}
        onOpenChange={(value) => (value ? null : open(null))}
        title={isRevoke ? "Encerrar o desconto" : "Recusar o desconto"}
        consequence={
          isRevoke
            ? "As parcelas em aberto a partir do mês escolhido voltam ao valor sem este desconto."
            : "O desconto não será aplicado. O Financeiro vê o motivo."
        }
        confirmLabel={isRevoke ? "Encerrar" : "Recusar"}
        cancelLabel="Voltar"
        destructive
        loading={pending}
        confirmDisabled={!reason.trim() || (isRevoke && !from)}
        onConfirm={() => void confirm()}
      >
        <div className="flex flex-col gap-4">
          {error ? (
            <InlineAlert tone="danger" title="Não foi possível concluir">
              {error.fieldErrors.from_month ?? error.detail}
            </InlineAlert>
          ) : null}
          {isRevoke ? (
            <Field id="revoke-from" label="Primeiro mês sem o desconto">
              {(c) => (
                <Input {...c} type="month" value={from} onChange={(e) => setFrom(e.target.value)} />
              )}
            </Field>
          ) : null}
          <Field id="decision-reason" label="Motivo">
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
