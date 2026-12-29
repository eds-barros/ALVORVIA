/** Almoxarifado: rótulos, caminhos e formatos (sem acesso à rede). */
import type { StatusTone } from "@/components/ui/status-badge";
import type { components } from "@/lib/api/schema";

type S = components["schemas"];
export type StockItem = S["StockItem"];
export type StockLocation = S["StockLocation"];
export type StockLevel = S["StockLevel"];
export type StockPage = S["StockPage"];
export type StockMovement = S["StockMovement"];
export type StockMovementPage = S["StockMovementPage"];
export type SupplyRequest = S["SupplyRequest"];
export type SupplyRequestPage = S["SupplyRequestPage"];
export type SupplyRequestOptions = S["SupplyRequestOptions"];
export type Measure = StockItem["measure"];

export const SUPPLIES = "/app/almoxarifado";
export const MOVEMENTS = `${SUPPLIES}/movimentos`;
export const REQUESTS = `${SUPPLIES}/requisicoes`;
export const ITEMS = `${SUPPLIES}/itens`;
export const LOCATIONS = `${SUPPLIES}/locais`;
export const MY_REQUESTS = `${SUPPLIES}/pedidos`;
export const TEACHER_REQUESTS = "/app/professor/material";
export const VIEW_STOCK = "supplies.stock.view";
export const MANAGE_STOCK = "supplies.stock.manage";
export const REQUEST_SUPPLIES = "supplies.request.create";
/** Mesmo teto do servidor (`MAX_REQUEST_ITEMS`). */
export const MAX_REQUEST_ITEMS = 30;

export const MEASURES: Record<Measure, { label: string; one: string; many: string }> = {
  unit: { label: "Unidade", one: "unidade", many: "unidades" },
  box: { label: "Caixa", one: "caixa", many: "caixas" },
  pack: { label: "Pacote", one: "pacote", many: "pacotes" },
  ream: { label: "Resma", one: "resma", many: "resmas" },
  kg: { label: "Quilograma (kg)", one: "kg", many: "kg" },
  l: { label: "Litro (L)", one: "L", many: "L" },
  m: { label: "Metro (m)", one: "m", many: "m" },
};

export const KINDS: Record<StockMovement["kind"], string> = {
  entry: "Entrada",
  exit: "Saída",
  transfer: "Transferência",
  count: "Contagem",
  request: "Requisição",
};

export const REQUEST_STATUS: Record<SupplyRequest["status"], { tone: StatusTone; label: string }> =
  {
    pending: { tone: "warning", label: "Aguardando" },
    delivered: { tone: "success", label: "Entregue" },
    rejected: { tone: "danger", label: "Recusada" },
    cancelled: { tone: "neutral", label: "Cancelada" },
  };

const number = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 3 });

/** `1500.500` → `1.500,5`. */
export const formatNumber = (value: string | number): string => number.format(Number(value));

/** 1,5 é singular; zero é plural. */
const isSingular = (value: number): boolean => Math.abs(value) > 0 && Math.abs(value) < 2;

/** `2.000` resmas → `2 resmas`. */
export function formatQuantity(value: string | number, measure: Measure): string {
  const name = MEASURES[measure];
  return `${formatNumber(value)} ${isSingular(Number(value)) ? name.one : name.many}`;
}

/** Variação do saldo, sempre com sinal. */
export const formatChange = (value: string, measure: Measure): string =>
  `${Number(value) > 0 ? "+" : "−"}${formatQuantity(Math.abs(Number(value)), measure)}`;

/** `4.500` → `4,5`, para editar. */
export const quantityField = (value: string): string => String(Number(value)).replace(".", ",");

export function stockStatus(level: Pick<StockLevel, "quantity" | "is_low">): {
  tone: StatusTone;
  label: string;
} {
  if (Number(level.quantity) === 0) return { tone: "danger", label: "Sem saldo" };
  return level.is_low
    ? { tone: "warning", label: "Repor" }
    : { tone: "success", label: "Disponível" };
}
