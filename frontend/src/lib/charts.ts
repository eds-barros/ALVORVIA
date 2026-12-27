import type { components } from "@/lib/api/schema";

type S = components["schemas"];

/** Contas dos gráficos do painel de início; funções puras, separadas do desenho. */

export const BANDS = [
  { label: "Excelente", range: "90% ou mais", color: "var(--chart-good)" },
  { label: "Bom", range: "de 70% a 89%", color: "var(--chart-blue)" },
  { label: "Regular", range: "de 50% a 69%", color: "var(--chart-amber)" },
  { label: "Atenção", range: "abaixo de 50%", color: "var(--chart-red)" },
] as const;

export const formatPercent = (value: number): string =>
  `${value.toLocaleString("pt-BR", { maximumFractionDigits: 1 })}%`;

export const share = (part: number, total: number): number =>
  total > 0 ? (part / total) * 100 : 0;

const MONTHS = "Jan Fev Mar Abr Mai Jun Jul Ago Set Out Nov Dez".split(" ");

/** `2026-12-01` → `Dez/26`. */
export function monthLabel(iso: string): string {
  return `${MONTHS[Number(iso.slice(5, 7)) - 1] ?? ""}/${iso.slice(2, 4)}`;
}

/** Topo do eixo: quatro intervalos iguais, no menor passo redondo que cabe o maior valor. */
export function niceMax(value: number): number {
  if (value <= 0) return 4;
  const step = value / 4;
  const power = 10 ** Math.floor(Math.log10(step));
  const factor = [1, 1.25, 1.5, 2, 2.5, 3, 4, 5, 6, 8, 10].find((f) => f * power >= step) ?? 10;
  return factor * power * 4;
}

/** Valor curto para o eixo: `R$ 250 mil`, `R$ 1,2 mi`. */
export function shortMoney(value: number): string {
  const text = (n: number) => n.toLocaleString("pt-BR", { maximumFractionDigits: 1 });
  if (value >= 1_000_000) return `R$ ${text(value / 1_000_000)} mi`;
  if (value >= 1_000) return `R$ ${text(value / 1_000)} mil`;
  return `R$ ${text(value)}`;
}

export interface MonthPoint {
  label: string;
  expected: number;
  received: number;
}

/** Estornos maiores que os pagamentos dariam barra negativa: a barra para em zero, e a tabela mostra o valor. */
export function monthPoints(rows: readonly S["FinanceMonth"][]): MonthPoint[] {
  return rows.map((r) => ({
    label: monthLabel(r.month),
    expected: Number(r.expected),
    received: Number(r.received),
  }));
}
