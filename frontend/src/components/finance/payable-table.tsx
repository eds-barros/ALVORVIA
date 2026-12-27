import { PayableActions } from "@/components/finance/payable-actions";
import { PayableDialog } from "@/components/finance/payable-form";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import { formatMonth } from "@/lib/finance";
import { formatDate, formatMoney } from "@/lib/format";
import { payableStatus, type Payable, type PayableOptions } from "@/lib/payables";

/** Contas a pagar. Sem `options`, o perfil não altera contas. */
export function PayableTable({
  items,
  options,
  showUnit = false,
}: {
  items: Payable[];
  options?: PayableOptions;
  showUnit?: boolean;
}) {
  const hasActions = items.some((x) => x.can_edit || x.can_pay || x.can_reverse || x.can_decide);
  return (
    <Table caption="Contas a pagar">
      <THead>
        <tr>
          <Th>Conta</Th>
          <Th>Vencimento</Th>
          <Th className="text-right">Valor</Th>
          <Th>Situação</Th>
          {hasActions ? <Th>Ações</Th> : null}
        </tr>
      </THead>
      <TBody>
        {items.map((x) => {
          const status = payableStatus(x);
          return (
            <tr key={x.id}>
              <Td className="min-w-56">
                <span className="font-medium">{x.description}</span>
                {x.series_count > 1 ? ` (${x.sequence} de ${x.series_count})` : ""}
                <span className="text-text-muted block text-xs">
                  {x.supplier_name}
                  {x.document_number ? `, documento ${x.document_number}` : ""}
                </span>
                <span className="text-text-muted block text-xs">
                  {x.category_name}
                  {showUnit ? `, ${x.unit_name}` : ""}
                </span>
              </Td>
              <Td className="whitespace-nowrap">
                {formatDate(x.due_date)}
                {x.competence.slice(0, 7) !== x.due_date.slice(0, 7) ? (
                  <span className="text-text-muted block text-xs">
                    Referente a {formatMonth(x.competence)}
                  </span>
                ) : null}
              </Td>
              <Td className="text-right whitespace-nowrap tabular-nums">
                {formatMoney(x.amount)}
                {x.series_total && x.series_total !== x.amount ? (
                  <span className="text-text-muted block text-xs">
                    Total: {formatMoney(x.series_total)}
                  </span>
                ) : null}
              </Td>
              <Td className="min-w-40">
                <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
                {x.status === "pending" && x.is_overdue ? (
                  <StatusBadge tone="danger" className="mt-1">
                    Vencida
                  </StatusBadge>
                ) : null}
                {x.paid_on ? (
                  <span className="text-text-muted block text-xs">
                    {formatMoney(x.paid_amount)} em {formatDate(x.paid_on)}
                  </span>
                ) : null}
                {x.status === "pending" ? (
                  <span className="text-text-muted block text-xs">
                    Lançada por {x.requested_by_name}
                  </span>
                ) : null}
                {x.status === "rejected" || x.status === "cancelled" ? (
                  <span className="text-text-muted block text-xs">{x.status_reason}</span>
                ) : null}
              </Td>
              {hasActions ? (
                <Td>
                  <div className="flex gap-1">
                    {x.can_edit && options ? <PayableDialog item={x} options={options} /> : null}
                    <PayableActions item={x} />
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
