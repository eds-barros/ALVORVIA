import Link from "next/link";

import { InstallmentActions } from "@/components/finance/installment-actions";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import { formatMonth, installmentStatus, type Installment } from "@/lib/finance";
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
  const hasActions = items.some((x) => x.can_manage);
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
                <Td>
                  {linkEnrollment ? (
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
              <Td className="whitespace-nowrap">
                {x.sequence} de {x.installments_count}
                <span className="text-text-muted block text-xs">
                  Referente a {formatMonth(x.competence)}
                </span>
              </Td>
              <Td className="whitespace-nowrap">{formatDate(x.due_date)}</Td>
              <Td className="text-right whitespace-nowrap tabular-nums">
                {formatMoney(x.amount)}
                {x.amount !== x.original_amount ? (
                  <span className="text-text-muted block text-xs">
                    Original: {formatMoney(x.original_amount)}
                  </span>
                ) : null}
              </Td>
              <Td>
                <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
                {x.cancel_label ? (
                  <span className="text-text-muted block text-xs">
                    {[x.cancel_label, x.cancel_reason].filter(Boolean).join(": ")}
                  </span>
                ) : null}
              </Td>
              {hasActions ? <Td>{x.can_manage ? <InstallmentActions item={x} /> : null}</Td> : null}
            </tr>
          );
        })}
      </TBody>
    </Table>
  );
}
