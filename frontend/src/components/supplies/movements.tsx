import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import { formatDateTime, formatMoney } from "@/lib/format";
import { formatChange, formatQuantity, KINDS, type StockMovement } from "@/lib/supplies";

function detail(x: StockMovement): string {
  const parts = [
    x.other_location_name
      ? `${Number(x.quantity) > 0 ? "De" : "Para"} ${x.other_location_name}`
      : "",
    x.document_number ? `Nota ${x.document_number}` : "",
    x.unit_cost ? `${formatMoney(x.unit_cost)} cada` : "",
    x.note,
  ];
  return parts.filter(Boolean).join(". ");
}

/** Histórico do estoque, do mais recente ao mais antigo. */
export function MovementTable({ items }: { items: readonly StockMovement[] }) {
  return (
    <Table caption="Movimentos do estoque">
      <THead>
        <tr>
          <Th>Data</Th>
          <Th>Item</Th>
          <Th>Movimento</Th>
          <Th className="text-right">Quantidade</Th>
          <Th className="text-right">Saldo depois</Th>
        </tr>
      </THead>
      <TBody>
        {items.map((x) => (
          <tr key={x.id}>
            <Td className="whitespace-nowrap">
              {formatDateTime(x.created_at)}
              <span className="text-text-muted block text-xs">{x.recorded_by_name}</span>
            </Td>
            <Td className="min-w-40">
              <span className="font-medium">{x.item_name}</span>
              <span className="text-text-muted block text-xs">
                {x.location_name}, {x.unit_name}
              </span>
            </Td>
            <Td className="min-w-40">
              {KINDS[x.kind]}
              {detail(x) ? (
                <span className="text-text-muted block text-xs">{detail(x)}</span>
              ) : null}
            </Td>
            <Td className="text-right whitespace-nowrap tabular-nums">
              {formatChange(x.quantity, x.measure)}
            </Td>
            <Td className="text-right whitespace-nowrap tabular-nums">
              {formatQuantity(x.balance, x.measure)}
            </Td>
          </tr>
        ))}
      </TBody>
    </Table>
  );
}
