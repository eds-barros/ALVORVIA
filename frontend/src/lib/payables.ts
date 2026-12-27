/** Contas a pagar e fluxo de caixa: rótulos, caminhos e contas de exibição (sem acesso à rede). */
import type { StatusTone } from "@/components/ui/status-badge";
import type { components } from "@/lib/api/schema";
import { monthLabel } from "@/lib/charts";
import { FINANCE } from "@/lib/finance";

type S = components["schemas"];
export type Payable = S["Payable"];
export type PayablePage = S["PayablePage"];
export type PayableOptions = S["PayableOptions"];
export type Supplier = S["Supplier"];
export type ExpenseCategory = S["ExpenseCategory"];
export type CashFlow = S["CashFlow"];

export const PAYABLES = `${FINANCE}/contas-a-pagar`;
export const SUPPLIERS = `${PAYABLES}/fornecedores`;
export const CATEGORIES = `${PAYABLES}/categorias`;
export const CASH_FLOW = `${FINANCE}/fluxo-de-caixa`;
/** Mesmo teto do servidor (`MAX_SERIES`). */
export const MAX_SERIES = 24;

export const PAYABLE_FILTERS = [
  { value: "pending", label: "Aguardando aprovação" },
  { value: "due", label: "A vencer" },
  { value: "overdue", label: "Vencidas" },
  { value: "paid", label: "Pagas" },
  { value: "rejected", label: "Recusadas" },
  { value: "cancelled", label: "Canceladas" },
] as const;

export const SERIES_MODES = [
  { value: "repeat", label: "Repetir o valor todo mês" },
  { value: "split", label: "Dividir o valor em parcelas" },
] as const;

export function payableStatus(item: Pick<Payable, "status" | "is_overdue">): {
  tone: StatusTone;
  label: string;
} {
  if (item.status === "pending") return { tone: "warning", label: "Aguardando aprovação" };
  if (item.status === "paid") return { tone: "success", label: "Paga" };
  if (item.status === "rejected") return { tone: "danger", label: "Recusada" };
  if (item.status === "cancelled") return { tone: "neutral", label: "Cancelada" };
  return item.is_overdue
    ? { tone: "danger", label: "Vencida" }
    : { tone: "info", label: "A vencer" };
}

/** Identifica a conta nos botões e nas janelas. */
export const payableLabel = (x: Pick<Payable, "description" | "supplier_name">): string =>
  `${x.description}, de ${x.supplier_name}`;

/** `11222333000181` → `11.222.333/0001-81`; `52998224725` → `529.982.247-25`. */
export function formatDocument(value: string): string {
  if (value.length === 14) {
    return `${value.slice(0, 2)}.${value.slice(2, 5)}.${value.slice(5, 8)}/${value.slice(8, 12)}-${value.slice(12)}`;
  }
  if (value.length === 11) {
    return `${value.slice(0, 3)}.${value.slice(3, 6)}.${value.slice(6, 9)}-${value.slice(9)}`;
  }
  return value;
}

export interface FlowPoint {
  label: string;
  received: number;
  toReceive: number;
  paid: number;
  toPay: number;
  projected: number;
}

export const flowPoints = (months: CashFlow["months"]): FlowPoint[] =>
  months.map((m) => ({
    label: monthLabel(m.month),
    received: Number(m.received),
    toReceive: Number(m.to_receive),
    paid: Number(m.paid),
    toPay: Number(m.to_pay),
    projected: Number(m.projected),
  }));
