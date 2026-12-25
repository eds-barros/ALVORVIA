"use client";

import { FlaskConical, QrCode } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import {
  chargeError,
  installmentLabel,
  installmentStatus,
  REVIEW_REASONS,
  type ChargeAttention,
  type Installment,
} from "@/lib/finance";
import { formatDate, formatMoney, todayIso } from "@/lib/format";

/** Emite boleto e PIX; no gateway de demonstração, também simula o pagamento. */
export function ChargeButtons({ item }: { item: Installment }) {
  const { run, pending, error, setError } = useAction();
  const [open, setOpen] = useState(false);
  const simulates = Boolean(item.charge?.can_simulate);
  if (!item.can_charge && !simulates) return null;
  const label = `${installmentLabel(item)} de ${item.student_name}`;
  const title = simulates ? "Simular pagamento" : "Emitir boleto e PIX";
  const isLate = item.due_date < todayIso();

  async function confirm() {
    const result = await run(() =>
      simulates
        ? bff("POST", `finance/charges/${item.charge?.id}/simulate`, {})
        : bff("POST", `finance/installments/${item.id}/charge`),
    );
    if (result.ok) setOpen(false);
  }

  return (
    <>
      <Button
        variant="ghost"
        size="sm"
        aria-label={`${title} da ${label}`}
        title={title}
        onClick={() => {
          setError(null);
          setOpen(true);
        }}
      >
        {simulates ? <FlaskConical aria-hidden="true" /> : <QrCode aria-hidden="true" />}
      </Button>
      <ConfirmDialog
        open={open}
        onOpenChange={setOpen}
        title={title}
        consequence={
          simulates
            ? `Demonstração: a ${label} é paga no gateway falso, sem dinheiro real.`
            : isLate
              ? `A ${label} está vencida. O PIX sai com a multa e os juros de hoje e vale só hoje.`
              : `A ${label} ganha boleto com PIX. A família vê os dois no portal.`
        }
        confirmLabel={simulates ? "Simular" : "Emitir"}
        cancelLabel="Voltar"
        loading={pending}
        onConfirm={() => void confirm()}
      >
        {error ? (
          <InlineAlert tone="danger" title="Não foi possível continuar">
            {error.detail}
          </InlineAlert>
        ) : null}
      </ConfirmDialog>
    </>
  );
}

function ResolutionDialog({
  item,
  accept,
  onClose,
}: {
  item: ChargeAttention;
  accept: boolean;
  onClose: () => void;
}) {
  const { run, pending, error } = useAction();
  const [reason, setReason] = useState("");
  const isRefund = item.review_reason === "refunded";
  const surplus = Number(item.received_amount) - Number(item.expected_amount ?? 0);

  async function confirm() {
    const result = await run(() =>
      bff("POST", `finance/charges/${item.id}/resolution`, { accept, reason }),
    );
    if (result.ok) onClose();
  }

  const consequence = !accept
    ? "A conferência termina sem mudar a parcela. Se o valor precisa voltar para a família, devolva antes no painel do gateway: o ALVORVIA não devolve dinheiro."
    : isRefund
      ? "O pagamento é estornado, e a parcela volta a ficar em aberto."
      : `A parcela recebe baixa com ${formatMoney(item.received_amount)}. ${
          surplus > 0
            ? "O valor a mais fica marcado para revisar a devolução."
            : "A parte da multa e dos juros que faltou é dispensada."
        }`;

  return (
    <ConfirmDialog
      open
      onOpenChange={(value) => (value ? undefined : onClose())}
      title={!accept ? "Encerrar sem baixa" : isRefund ? "Estornar" : "Dar baixa"}
      consequence={consequence}
      confirmLabel={!accept ? "Encerrar" : isRefund ? "Estornar" : "Dar baixa"}
      cancelLabel="Voltar"
      destructive={accept && isRefund}
      loading={pending}
      confirmDisabled={!reason.trim()}
      onConfirm={() => void confirm()}
    >
      <div className="flex flex-col gap-4">
        {error ? (
          <InlineAlert tone="danger" title="Não foi possível concluir">
            {error.detail}
          </InlineAlert>
        ) : null}
        <Field id="resolution-reason" label="Motivo">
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
  );
}

function RetryButton({ item }: { item: ChargeAttention }) {
  const { run, pending, error } = useAction();
  return (
    <div className="flex flex-col gap-1">
      <Button
        variant="secondary"
        size="sm"
        loading={pending}
        aria-label={`Emitir de novo a ${installmentLabel(item)} de ${item.student_name}`}
        onClick={() =>
          void run(() => bff("POST", `finance/installments/${item.installment_id}/charge`))
        }
      >
        Emitir de novo
      </Button>
      {error ? (
        <span role="alert" className="text-danger text-xs">
          {error.detail}
        </span>
      ) : null}
    </div>
  );
}

/** Pagamentos a conferir e cobranças com falha (HU-FIN-003). */
export function ChargeAttentionList({ items }: { items: ChargeAttention[] }) {
  const [target, setTarget] = useState<{ item: ChargeAttention; accept: boolean } | null>(null);
  return (
    <>
      <Table caption="Cobranças a resolver">
        <THead>
          <tr>
            <Th>Aluno</Th>
            <Th>Parcela</Th>
            <Th>Problema</Th>
            <Th className="text-right">Recebido</Th>
            <Th>Ações</Th>
          </tr>
        </THead>
        <TBody>
          {items.map((x) => {
            const isReview = x.status === "review";
            const name = `${installmentLabel(x)} de ${x.student_name}`;
            return (
              <tr key={x.id}>
                <Td className="min-w-48">
                  <span className="font-medium">{x.student_name}</span>
                  <span className="text-text-muted block text-xs">
                    Responsável financeiro: {x.payer_name} · {x.unit_name}
                  </span>
                </Td>
                <Td className="whitespace-nowrap">
                  {x.description || x.sequence} · {formatDate(x.due_date)}
                  <span className="text-text-muted block text-xs">
                    {
                      installmentStatus({
                        status: x.installment_status,
                        is_overdue: x.due_date < todayIso(),
                      }).label
                    }
                  </span>
                </Td>
                <Td className="min-w-56">
                  <StatusBadge tone={isReview ? "danger" : "warning"}>
                    {isReview ? "Conferir pagamento" : "Não emitida"}
                  </StatusBadge>
                  <span className="text-text-muted block text-xs">
                    {isReview ? REVIEW_REASONS[x.review_reason] : chargeError(x.error)}
                  </span>
                </Td>
                <Td className="text-right whitespace-nowrap tabular-nums">
                  {x.received_amount ? formatMoney(x.received_amount) : "—"}
                  {x.received_on ? (
                    <span className="text-text-muted block text-xs">
                      em {formatDate(x.received_on)}
                      {x.expected_amount ? ` · devido ${formatMoney(x.expected_amount)}` : ""}
                    </span>
                  ) : null}
                </Td>
                <Td>
                  {isReview ? (
                    <div className="flex flex-wrap gap-2">
                      {x.can_accept ? (
                        <Button
                          size="sm"
                          aria-label={`${x.review_reason === "refunded" ? "Estornar" : "Dar baixa"} na ${name}`}
                          onClick={() => setTarget({ item: x, accept: true })}
                        >
                          {x.review_reason === "refunded" ? "Estornar" : "Dar baixa"}
                        </Button>
                      ) : null}
                      <Button
                        size="sm"
                        variant="secondary"
                        aria-label={`Encerrar sem baixa a ${name}`}
                        onClick={() => setTarget({ item: x, accept: false })}
                      >
                        Encerrar sem baixa
                      </Button>
                    </div>
                  ) : (
                    <RetryButton item={x} />
                  )}
                </Td>
              </tr>
            );
          })}
        </TBody>
      </Table>
      {target ? <ResolutionDialog {...target} onClose={() => setTarget(null)} /> : null}
    </>
  );
}
