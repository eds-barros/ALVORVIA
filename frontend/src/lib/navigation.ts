/**
 * Navegação por área (arquitetura de informação §2).
 *
 * Um item só aparece se o módulo estiver contratado (HU-PLT-002) e o usuário tiver a
 * permissão exigida (ADR-0007), ambos lidos de `GET /api/v1/access/me` (ou
 * `/platform/me` no Console). O menu só esconde: a API continua negando por conta própria.
 *
 * Os códigos seguem `<modulo>.<recurso>.<acao>`. Os itens de `access`, `audit`, `institution`, `people` e `platform`
 * usam o catálogo real (docs/seguranca/matriz-permissoes.md). Os dos módulos ainda não
 * implementados são **previstos** e serão conferidos no ciclo de cada módulo.
 */
export type NavIcon =
  | "home"
  | "users"
  | "clipboard"
  | "graduation"
  | "wallet"
  | "megaphone"
  | "settings"
  | "calendar"
  | "calendarRange"
  | "book"
  | "bell"
  | "more"
  | "building"
  | "layers"
  | "userCog"
  | "shield"
  | "lifebuoy"
  | "history";

export interface NavItem {
  id: string;
  label: string;
  href: string;
  icon: NavIcon;
  module?: string;
  permission?: string;
}

export interface AccessContext {
  modules: ReadonlySet<string>;
  permissions: ReadonlySet<string>;
}

export const EMPTY_ACCESS: AccessContext = { modules: new Set(), permissions: new Set() };

/** Monta o contexto de acesso a partir das listas devolvidas pela API. */
export function accessContext(
  permissions: readonly string[],
  modules: readonly string[] = [],
): AccessContext {
  return { modules: new Set(modules), permissions: new Set(permissions) };
}

export function visibleNavItems(items: readonly NavItem[], access: AccessContext): NavItem[] {
  return items.filter(
    (item) =>
      (!item.module || access.modules.has(item.module)) &&
      (!item.permission || access.permissions.has(item.permission)),
  );
}

/** Item ativo: o de prefixo mais longo que casa com o caminho atual. */
export function activeNavItemId(items: readonly NavItem[], pathname: string): string | null {
  let best: NavItem | null = null;
  for (const item of items) {
    const matches = pathname === item.href || pathname.startsWith(`${item.href}/`);
    if (matches && (!best || item.href.length > best.href.length)) best = item;
  }
  return best?.id ?? null;
}

export const BACKOFFICE_NAV: readonly NavItem[] = [
  { id: "home", label: "Início", href: "/app", icon: "home" },
  {
    id: "people",
    label: "Pessoas",
    href: "/app/pessoas",
    icon: "users",
    permission: "people.person.view",
  },
  {
    id: "enrollment",
    label: "Matrículas",
    href: "/app/matriculas",
    icon: "clipboard",
    module: "enrollment",
    permission: "enrollment.enrollment.view",
  },
  {
    id: "academic",
    label: "Acadêmico",
    href: "/app/academico",
    icon: "graduation",
    module: "academic",
    permission: "academic.section.view",
  },
  {
    id: "finance",
    label: "Financeiro",
    href: "/app/financeiro",
    icon: "wallet",
    module: "finance",
    permission: "finance.installment.view",
  },
  {
    id: "communication",
    label: "Comunicação",
    href: "/app/comunicacao",
    icon: "megaphone",
    module: "communication",
    permission: "communication.notice.view",
  },
  {
    id: "units",
    label: "Unidades",
    href: "/app/unidades",
    icon: "building",
    permission: "institution.unit.view",
  },
  {
    id: "periods",
    label: "Períodos letivos",
    href: "/app/periodos",
    icon: "calendarRange",
    permission: "institution.calendar.view",
  },
  {
    id: "calendar",
    label: "Calendário",
    href: "/app/calendario",
    icon: "calendar",
    permission: "institution.calendar.view",
  },
  {
    id: "parameters",
    label: "Parâmetros",
    href: "/app/parametros",
    icon: "settings",
    permission: "institution.parameter.view",
  },
  {
    id: "users",
    label: "Usuários",
    href: "/app/usuarios",
    icon: "userCog",
    permission: "access.user.view",
  },
  {
    id: "roles",
    label: "Perfis",
    href: "/app/perfis",
    icon: "shield",
    permission: "access.role.view",
  },
  {
    id: "support",
    label: "Acesso do suporte",
    href: "/app/suporte",
    icon: "lifebuoy",
    permission: "access.support_grant.manage",
  },
  {
    id: "audit",
    label: "Auditoria",
    href: "/app/auditoria",
    icon: "history",
    permission: "audit.entry.view",
  },
];

export const TEACHER_NAV: readonly NavItem[] = [
  { id: "today", label: "Hoje", href: "/app/professor", icon: "calendar" },
  {
    id: "sections",
    label: "Minhas turmas",
    href: "/app/professor/turmas",
    icon: "book",
    module: "academic",
    permission: "academic.diary.edit",
  },
  {
    id: "notices",
    label: "Avisos",
    href: "/app/professor/avisos",
    icon: "bell",
    module: "communication",
  },
];

export const PORTAL_NAV: readonly NavItem[] = [
  { id: "home", label: "Início", href: "/portal", icon: "home" },
  {
    id: "academic",
    label: "Acadêmico",
    href: "/portal/academico",
    icon: "graduation",
    module: "academic",
  },
  {
    id: "finance",
    label: "Financeiro",
    href: "/portal/financeiro",
    icon: "wallet",
    module: "finance",
  },
  { id: "notices", label: "Avisos", href: "/portal/avisos", icon: "bell", module: "communication" },
  { id: "more", label: "Mais", href: "/portal/mais", icon: "more" },
];

export const CONSOLE_NAV: readonly NavItem[] = [
  { id: "home", label: "Início", href: "/console", icon: "home" },
  {
    id: "tenants",
    label: "Instituições",
    href: "/console/instituicoes",
    icon: "building",
    permission: "platform.tenant.view",
  },
  {
    id: "plans",
    label: "Planos e módulos",
    href: "/console/planos",
    icon: "layers",
    permission: "platform.plan.view",
  },
  {
    id: "audit",
    label: "Auditoria",
    href: "/console/auditoria",
    icon: "history",
    permission: "platform.audit.view",
  },
];
