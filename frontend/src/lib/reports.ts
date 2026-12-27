/** Relatórios operacionais (RF-BI-002): quem pode exportar o quê e os caminhos da API. */
import type { components } from "@/lib/api/schema";
import { queryString } from "@/lib/server/params";

export type ReportPeriod = components["schemas"]["ReportPeriod"];
export type ReportUnit = components["schemas"]["ReportOption"];

export const REPORTS = "/app/relatorios";

/** Exportar exige a permissão de exportação **e** a da consulta; a API confere as duas. */
export const REPORT_RULES = {
  students: {
    module: "enrollment",
    permissions: ["enrollment.report.export", "enrollment.enrollment.view"],
  },
  classes: { module: "academic", permissions: ["academic.report.export", "academic.diary.view"] },
  delinquency: {
    module: "finance",
    permissions: ["finance.report.export", "finance.delinquency.view"],
  },
  installments: {
    module: "finance",
    permissions: ["finance.report.export", "finance.installment.view"],
  },
  payables: { module: "finance", permissions: ["finance.report.export", "finance.payable.view"] },
} as const;

export type ReportKind = keyof typeof REPORT_RULES;

export function canExport(
  access: { modules: readonly string[]; permissions: readonly string[] },
  kind: ReportKind,
): boolean {
  const { module, permissions } = REPORT_RULES[kind];
  return (
    access.modules.includes(module) && permissions.every((p) => access.permissions.includes(p))
  );
}

export const STUDENT_STATUSES = [
  { value: "active", label: "Ativas" },
  { value: "all", label: "Todas" },
  { value: "pending", label: "Pendentes" },
  { value: "locked", label: "Trancadas" },
  { value: "transferred", label: "Transferidas" },
  { value: "cancelled", label: "Canceladas" },
  { value: "completed", label: "Concluídas" },
] as const;

export function reportPath(path: string, values: Record<string, string> = {}): string {
  return `${path}${queryString(values)}`;
}

/** Primeiro e último dia do mês da data (AAAA-MM-DD). */
export function monthRange(iso: string): { from: string; to: string } {
  const [year = 0, month = 1] = iso.split("-").map(Number);
  const last = new Date(Date.UTC(year, month, 0)).getUTCDate();
  const prefix = iso.slice(0, 7);
  return { from: `${prefix}-01`, to: `${prefix}-${last}` };
}
