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
export type DiscountGrant = S["DiscountGrant"];
export type DiscountType = S["DiscountType"];
export type PaymentQuote = S["PaymentQuote"];
export type InstallmentCharge = S["InstallmentCharge"];
export type ChargeAttention = S["ChargeAttention"];
export type Gateway = S["Gateway"];
export type PortalInstallment = S["PortalInstallment"];
export type PortalInstallmentDetail = S["PortalInstallmentDetail"];
export type Delinquency = S["Delinquency"];
export type Debtor = S["Debtor"];
export type DebtorNotice = S["DebtorNotice"];
export type Dunning = S["Dunning"];
export type DunningStep = S["DunningStep"];

export const FINANCE = "/app/financeiro";
export const PLANS = `${FINANCE}/planos`;
export const PENDING = `${FINANCE}/pendentes`;
export const DISCOUNTS = `${FINANCE}/descontos`;
export const DISCOUNT_TYPES = `${DISCOUNTS}/tipos`;
export const CHARGES = `${FINANCE}/cobrancas`;
export const GATEWAY = `${FINANCE}/gateway`;
export const DELINQUENCY = `${FINANCE}/inadimplencia`;
export const DUNNING = `${FINANCE}/regua`;
export const BALANCES = `${FINANCE}/saldos`;
export const PORTAL_FINANCE = "/portal/financeiro";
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
  { value: "paid", label: "Pagas" },
  { value: "waived", label: "Isentas" },
  { value: "cancelled", label: "Canceladas" },
  { value: "review", label: "Pagas a revisar" },
] as const;

export const STACKINGS = [
  { value: "highest", label: "Vale só o maior" },
  { value: "sum", label: "Somar os percentuais" },
  { value: "cascade", label: "Aplicar um sobre o resultado do outro" },
] as const;

export const PAYMENT_METHODS = [
  { value: "pix", label: "PIX" },
  { value: "cash", label: "Dinheiro" },
  { value: "transfer", label: "Transferência" },
  { value: "card", label: "Cartão" },
  { value: "check", label: "Cheque" },
  { value: "bank_slip", label: "Boleto" },
] as const;

export const DISCOUNT_KINDS = [
  { value: "scholarship", label: "Bolsa" },
  { value: "siblings", label: "Irmãos" },
  { value: "agreement", label: "Convênio" },
  { value: "commercial", label: "Comercial" },
] as const;

const GRANT_STATUS: Record<DiscountGrant["status"], { tone: StatusTone; label: string }> = {
  pending: { tone: "warning", label: "Aguardando aprovação" },
  approved: { tone: "success", label: "Aprovado" },
  rejected: { tone: "danger", label: "Recusado" },
  revoked: { tone: "neutral", label: "Encerrado" },
};
export const grantStatus = (status: DiscountGrant["status"]) => GRANT_STATUS[status];

const CHARGE_ERRORS: Record<string, string> = {
  payer_without_cpf: "Falta o CPF do responsável financeiro no cadastro.",
  gateway_rejected: "O gateway recusou os dados. Confira o CPF, o valor e a chave de API.",
  gateway_unavailable: "O gateway não respondeu.",
};
export const chargeError = (code: string): string =>
  CHARGE_ERRORS[code] ?? "Não foi possível emitir a cobrança.";

/** Situação da cobrança para a equipe; vazio quando não há o que mostrar. */
export function chargeLabel(charge: InstallmentCharge | null): string {
  if (!charge) return "";
  if (charge.status === "issued")
    return charge.is_day_only ? "PIX do dia emitido" : "Boleto e PIX emitidos";
  if (charge.status === "queued") return "Boleto e PIX em emissão";
  if (charge.status === "failed") return "Falha ao emitir a cobrança";
  return charge.status === "review" ? "Pagamento a conferir" : "";
}

export const REVIEW_REASONS: Record<string, string> = {
  amount: "O valor pago é diferente do devido",
  not_open: "A parcela já não estava em aberto",
  refunded: "O pagamento foi devolvido no gateway",
};

export const GATEWAY_NAMES: Record<string, string> = { asaas: "Asaas", fake: "Demonstração" };

/** `12.50` → `12,5%`. */
export const formatPercent = (value: string | null | undefined): string =>
  value ? `${Number(value).toLocaleString("pt-BR", { maximumFractionDigits: 2 })}%` : "—";

/** Meses em que o desconto vale. */
export function grantPeriod(g: Pick<DiscountGrant, "start_month" | "end_month">): string {
  if (g.start_month && g.end_month) {
    return g.end_month < g.start_month
      ? "Nenhum mês"
      : `${formatMonth(g.start_month)} a ${formatMonth(g.end_month)}`;
  }
  if (g.start_month) return `A partir de ${formatMonth(g.start_month)}`;
  return g.end_month ? `Até ${formatMonth(g.end_month)}` : "Todas as parcelas";
}

export function installmentStatus(item: Pick<Installment, "status" | "is_overdue">): {
  tone: StatusTone;
  label: string;
} {
  if (item.status === "cancelled") return { tone: "neutral", label: "Cancelada" };
  if (item.status === "paid") return { tone: "success", label: "Paga" };
  if (item.status === "waived") return { tone: "neutral", label: "Isenta" };
  return item.is_overdue
    ? { tone: "danger", label: "Vencida" }
    : { tone: "info", label: "A vencer" };
}

type Named = Pick<Installment, "sequence" | "description">;

/** Nome curto, no meio de uma frase no feminino. Saldo importado não tem número de parcela. */
export const installmentLabel = (x: Named): string =>
  x.description ? `cobrança ${x.description}` : `parcela ${x.sequence}`;

/** Título da parcela: o número dela no plano ou a descrição do saldo importado. */
export const installmentTitle = (x: Named & { installments_count: number }): string =>
  x.description || `Parcela ${x.sequence} de ${x.installments_count}`;

export const sentence = (text: string): string => text.charAt(0).toUpperCase() + text.slice(1);

/** Faixas de atraso, na ordem em que a API as devolve. */
export const DELAY_BUCKETS = [
  "1 a 30 dias",
  "31 a 60 dias",
  "61 a 90 dias",
  "Mais de 90 dias",
] as const;

/** Mesmo limite do servidor (`MAX_STEPS`). */
export const MAX_DUNNING_STEPS = 10;

/** `-3` → `3 dias antes do vencimento`. */
export function offsetLabel(days: number): string {
  if (days === 0) return "No dia do vencimento";
  const count = Math.abs(days) === 1 ? "1 dia" : `${Math.abs(days)} dias`;
  return `${count} ${days < 0 ? "antes" : "depois"} do vencimento`;
}

/** O que aconteceu com o último lembrete do responsável. */
export function noticeLabel(outcome: DebtorNotice["outcome"]): string {
  if (outcome === "sent") return "Enviado";
  return outcome === "muted" ? "Lembretes desativados" : "Sem acesso ao portal";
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
