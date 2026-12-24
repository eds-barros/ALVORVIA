/** Rótulos e regras de exibição do Financeiro (sem acesso à rede). */
import type { StatusTone } from "@/components/ui/status-badge";
import type { components } from "@/lib/api/schema";

type S = components["schemas"];
export type Installment = S["Installment"];
export type InstallmentPage = S["InstallmentPage"];
export type PaymentPlan = S["PaymentPlan"];
export type PaymentPlanInput = S["PaymentPlanInput"];
export type PlanOptions = S["PlanOptions"];
export type PreviewLine = S["PlanPreviewLine"];
export type PendingList = S["PendingList"];
export type EnrollmentFinance = S["EnrollmentFinance"];

export const FINANCE = "/app/financeiro";
export const PLANS = `${FINANCE}/planos`;
export const PENDING = `${FINANCE}/pendentes`;
/** Mesmo teto do servidor (`GENERATE_LIMIT` e `PENDING_LIMIT`). */
export const GENERATE_LIMIT = 200;
export const MAX_INSTALLMENTS = 24;

export const LATE_ENTRY = [
  { value: "remaining", label: "Só as parcelas a partir do mês da matrícula" },
  { value: "full", label: "Todas as parcelas do plano" },
] as const;

export const CHANGE_POLICIES = [
  { value: "cancel_future", label: "Cancelar as parcelas dos meses seguintes" },
  { value: "prorate", label: "Cancelar as seguintes e cobrar o mês pelos dias" },
  { value: "keep", label: "Manter todas as parcelas" },
] as const;

export const INSTALLMENT_FILTERS = [
  { value: "due", label: "A vencer" },
  { value: "overdue", label: "Vencidas" },
  { value: "cancelled", label: "Canceladas" },
] as const;

export function installmentStatus(item: Pick<Installment, "status" | "is_overdue">): {
  tone: StatusTone;
  label: string;
} {
  if (item.status === "cancelled") return { tone: "neutral", label: "Cancelada" };
  return item.is_overdue
    ? { tone: "danger", label: "Vencida" }
    : { tone: "info", label: "A vencer" };
}

/** `2027-03-01` → `03/2027`. */
export function formatMonth(value: string): string {
  const [year, month] = value.split("-");
  return year && month ? `${month}/${year}` : "—";
}

/** `1.234,56`, `1234,56` ou `1234.56` → `1234.56`; texto inválido fica como está, e a API recusa. */
export function moneyInput(value: string): string {
  const text = value.trim().replace(/^R\$\s*/, "");
  return text.includes(",") || /^\d{1,3}(\.\d{3})+$/.test(text)
    ? text.replaceAll(".", "").replace(",", ".")
    : text;
}

/** `1234.56` → `1234,56`, para editar. */
export const moneyField = (value: string | undefined): string => (value ?? "").replace(".", ",");
