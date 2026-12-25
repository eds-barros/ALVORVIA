import Link from "next/link";

import { ChargeButtons } from "@/components/finance/charge-actions";
import { InstallmentActions } from "@/components/finance/installment-actions";
import { PaymentButton, ReversalButton } from "@/components/finance/payment-dialog";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import {
  chargeError,
  chargeLabel,
  formatMonth,
  installmentStatus,
  type Installment,
} from "@/lib/finance";
import { formatDate, formatMoney } from "@/lib/format";

/** Parcelas. `showStudent` acrescenta aluno e responsável; na matrícula, eles já estão no título. */
export function InstallmentTable({
  items,
  showStudent = false,
  linkEnrollment = false,
}: {
  items: Installment[];
  showStudent?: boolean;
  linkEnrollment?: boolean;
}) {
  const hasActions = items.some(
    (x) => x.can_manage || x.can_receive || x.can_reverse || x.can_charge || x.charge?.can_simulate,
  );
  return (
    <Table caption="Parcelas">
      <THead>
        <tr>
          {showStudent ? <Th>Aluno</Th> : null}
          <Th>Parcela</Th>
          <Th>Vencimento</Th>
          <Th className="text-right">Valor</Th>
          <Th>Situação</Th>
          {hasActions ? <Th>Ações</Th> : null}
        </tr>
      </THead>
      <TBody>
        {items.map((x) => {
          const status = installmentStatus(x);
          return (
            <tr key={x.id}>
              {showStudent ? (
                <Td className="min-w-48">
                  {linkEnrollment && x.enrollment_id ? (
                    <Link
                      href={`/app/matriculas/${x.enrollment_id}`}
                      className="text-link font-medium underline-offset-2 hover:underline"
                    >
                      {x.student_name}
                    </Link>
                  ) : (
                    <span className="font-medium">{x.student_name}</span>
                  )}
                  <span className="text-text-muted block text-xs">
                    Responsável financeiro: {x.payer_name} · {x.unit_name}
                  </span>
                </Td>
              ) : null}
              <Td className={x.description ? "min-w-40" : "whitespace-nowrap"}>
                {x.description || `${x.sequence} de ${x.installments_count}`}
                <span className="text-text-muted block text-xs">
                  {x.description ? "Saldo importado" : `Referente a ${formatMonth(x.competence)}`}
                </span>
              </Td>
              <Td className="whitespace-nowrap">{formatDate(x.due_date)}</Td>
              <Td className="text-right whitespace-nowrap tabular-nums">
                {formatMoney(x.net_amount)}
                {x.net_amount !== x.original_amount ? (
                  <span className="text-text-muted block text-xs">
                    Original: {formatMoney(x.original_amount)}
                  </span>
                ) : null}
                {x.due_today && x.due_today !== x.net_amount ? (
                  <span className="text-text-muted block text-xs">
                    Hoje: {formatMoney(x.due_today)}
                  </span>
                ) : null}
              </Td>
              <Td>
                <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
                {x.paid_on ? (
                  <span className="text-text-muted block text-xs">
                    {formatMoney(x.paid_amount)} em {formatDate(x.paid_on)}
                  </span>
                ) : null}
                {x.charge ? (
                  <span
                    className="text-text-muted block text-xs"
                    title={x.charge.error ? chargeError(x.charge.error) : undefined}
                  >
                    {chargeLabel(x.charge)}
                  </span>
                ) : null}
                {x.needs_review ? (
                  <StatusBadge tone="warning" className="mt-1">
                    Revisar devolução
                  </StatusBadge>
                ) : null}
                {x.cancel_label ? (
                  <span className="text-text-muted block text-xs">
                    {[x.cancel_label, x.cancel_reason].filter(Boolean).join(": ")}
                  </span>
                ) : null}
              </Td>
              {hasActions ? (
                <Td>
                  <div className="flex gap-1">
                    {x.can_receive ? <PaymentButton item={x} /> : null}
                    <ChargeButtons item={x} />
                    {x.can_reverse ? <ReversalButton item={x} /> : null}
                    {x.can_manage ? <InstallmentActions item={x} /> : null}
                  </div>
                </Td>
              ) : null}
            </tr>
          );
        })}
      </TBody>
    </Table>
  );
}
