/** Rótulos e tons das situações exibidas nas telas (iguais aos `TextChoices` do backend). */
import type { StatusTone } from "@/components/ui/status-badge";

export interface StatusLabel {
  label: string;
  tone: StatusTone;
}

function lookup(table: Record<string, StatusLabel>, value: string): StatusLabel {
  return table[value] ?? { label: value, tone: "neutral" };
}

const MEMBERSHIP: Record<string, StatusLabel> = {
  invited: { label: "Convidado", tone: "info" },
  active: { label: "Ativo", tone: "success" },
  suspended: { label: "Suspenso", tone: "warning" },
  revoked: { label: "Revogado", tone: "neutral" },
};

const TENANT: Record<string, StatusLabel> = {
  provisioning: { label: "Em provisionamento", tone: "info" },
  failed: { label: "Falha no provisionamento", tone: "danger" },
  onboarding: { label: "Em implantação", tone: "info" },
  active: { label: "Ativo", tone: "success" },
  suspended: { label: "Suspenso", tone: "warning" },
  cancelled: { label: "Cancelado", tone: "neutral" },
};

const INVOICE: Record<string, StatusLabel> = {
  open: { label: "Em aberto", tone: "warning" },
  paid: { label: "Paga", tone: "success" },
  cancelled: { label: "Cancelada", tone: "neutral" },
};

const OUTCOME: Record<string, StatusLabel> = {
  success: { label: "Sucesso", tone: "success" },
  denied: { label: "Negado", tone: "warning" },
  failure: { label: "Falha", tone: "danger" },
};

export const membershipStatus = (value: string) => lookup(MEMBERSHIP, value);
export const tenantStatus = (value: string) => lookup(TENANT, value);
export const invoiceStatus = (value: string) => lookup(INVOICE, value);
export const auditOutcome = (value: string) => lookup(OUTCOME, value);

export const MEMBERSHIP_STATUSES = Object.entries(MEMBERSHIP).map(([value, l]) => ({
  value,
  label: l.label,
}));
export const TENANT_STATUSES = Object.entries(TENANT).map(([value, l]) => ({
  value,
  label: l.label,
}));

export const AUDIT_ACTIONS: ReadonlyArray<{ value: string; label: string }> = [
  { value: "create", label: "Criação" },
  { value: "update", label: "Alteração" },
  { value: "delete", label: "Exclusão" },
  { value: "view_sensitive", label: "Consulta a dado sensível" },
  { value: "export", label: "Exportação" },
  { value: "login", label: "Login" },
  { value: "login_failed", label: "Falha de login" },
  { value: "logout", label: "Logout" },
  { value: "mfa", label: "Evento de MFA" },
  { value: "password_change", label: "Troca de senha" },
  { value: "permission_denied", label: "Acesso negado" },
  { value: "permission_change", label: "Alteração de permissões" },
];

export const AUDIT_OUTCOMES = Object.entries(OUTCOME).map(([value, l]) => ({
  value,
  label: l.label,
}));

export const ACTOR_TYPES: Readonly<Record<string, string>> = {
  user: "Usuário",
  system: "Sistema",
  support: "Suporte da plataforma",
  anonymous: "Anônimo",
};

export function auditActionLabel(value: string): string {
  return AUDIT_ACTIONS.find((item) => item.value === value)?.label ?? value;
}
