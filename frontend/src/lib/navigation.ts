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
import { REPORT_RULES, REPORTS } from "@/lib/reports";

export type NavIcon =
  | "home"
  | "users"
  | "clipboard"
  | "graduation"
  | "wallet"
  | "receipt"
  | "chart"
  | "megaphone"
  | "settings"
  | "calendar"
  | "calendarRange"
  | "book"
  | "school"
  | "notebook"
  | "bell"
  | "more"
  | "building"
  | "layers"
  | "userCog"
  | "shield"
  | "lifebuoy"
  | "history"
  | "door"
  | "fileUp"
  | "clock"
  | "privacy"
  | "report"
  | "occurrence"
  | "documentCheck"
  | "timetable"
  | "stock"
  | "supplyRequest"
  | "supplyOrder";

export interface NavItem {
  id: string;
  label: string;
  href: string;
  icon: NavIcon;
  module?: string;
  permission?: string;
  /** Alternativas: basta uma delas, com o módulo contratado e todas as permissões. */
  anyOf?: readonly { module: string; permissions: readonly string[] }[];
  /** Categoria do menu lateral. Sem grupo, o item fica solto no topo. */
  group?: string;
  /** Outras rotas que pertencem a esta seção (ex.: a matriz, aberta a partir do curso). */
  aliases?: readonly string[];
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
      (!item.permission || access.permissions.has(item.permission)) &&
      (!item.anyOf ||
        item.anyOf.some(
          (rule) =>
            access.modules.has(rule.module) &&
            rule.permissions.every((p) => access.permissions.has(p)),
        )),
  );
}

export interface NavGroup {
  /** `null` = itens soltos, sem título. */
  label: string | null;
  items: NavItem[];
}

/** Agrupa por categoria na ordem do menu. Categoria sem item visível não aparece. */
export function navGroups(items: readonly NavItem[]): NavGroup[] {
  const groups: NavGroup[] = [];
  for (const item of items) {
    const label = item.group ?? null;
    const group = groups.find((g) => g.label === label);
    if (group) group.items.push(item);
    else groups.push({ label, items: [item] });
  }
  return groups;
}

/** Item ativo: o de prefixo mais longo que casa com o caminho atual. */
export function activeNavItemId(items: readonly NavItem[], pathname: string): string | null {
  let best: NavItem | null = null;
  let bestLength = 0;
  for (const item of items) {
    for (const href of [item.href, ...(item.aliases ?? [])]) {
      const matches = pathname === href || pathname.startsWith(`${href}/`);
      if (matches && href.length > bestLength) {
        best = item;
        bestLength = href.length;
      }
    }
  }
  return best?.id ?? null;
}

export const BACKOFFICE_NAV: readonly NavItem[] = [
  { id: "home", label: "Início", href: "/app", icon: "home" },
  {
    // Reúne relatórios de vários módulos: aparece para quem pode exportar ao menos um.
    id: "reports",
    label: "Relatórios",
    href: REPORTS,
    icon: "report",
    anyOf: Object.values(REPORT_RULES),
  },
  {
    id: "people",
    label: "Pessoas",
    href: "/app/pessoas",
    icon: "users",
    group: "Secretaria",
    permission: "people.person.view",
  },
  {
    id: "enrollment",
    label: "Matrículas",
    href: "/app/matriculas",
    icon: "clipboard",
    group: "Secretaria",
    module: "enrollment",
    permission: "enrollment.enrollment.view",
  },
  {
    id: "pendingDocuments",
    label: "Documentos",
    href: "/app/matriculas/documentos",
    icon: "documentCheck",
    group: "Secretaria",
    module: "enrollment",
    permission: "enrollment.enrollment.view",
  },
  {
    id: "academic",
    label: "Diários",
    href: "/app/academico",
    icon: "graduation",
    group: "Pedagógico",
    module: "academic",
    permission: "academic.diary.view",
  },
  {
    id: "teacher",
    label: "Minhas aulas",
    href: "/app/professor",
    icon: "notebook",
    group: "Pedagógico",
    module: "academic",
    permission: "academic.diary.edit",
  },
  {
    id: "occurrences",
    label: "Ocorrências",
    href: "/app/ocorrencias",
    icon: "occurrence",
    group: "Pedagógico",
    module: "academic",
    permission: "pedagogical.occurrence.register",
  },
  {
    id: "calendar",
    label: "Calendário",
    href: "/app/calendario",
    icon: "calendar",
    group: "Pedagógico",
    permission: "institution.calendar.view",
  },
  {
    id: "timetables",
    label: "Horários",
    href: "/app/academico/horarios",
    icon: "timetable",
    group: "Pedagógico",
    module: "academic",
    permission: "scheduling.timetable.view",
  },
  {
    id: "class-groups",
    label: "Turmas",
    href: "/app/turmas",
    icon: "school",
    group: "Pedagógico",
    permission: "curriculum.class.view",
  },
  {
    id: "offers",
    label: "Ofertas",
    href: "/app/ofertas",
    icon: "notebook",
    group: "Pedagógico",
    permission: "curriculum.class.view",
  },
  {
    id: "subjects",
    label: "Disciplinas",
    href: "/app/disciplinas",
    icon: "book",
    group: "Pedagógico",
    permission: "curriculum.structure.view",
  },
  {
    id: "programs",
    label: "Cursos e matrizes",
    href: "/app/cursos",
    aliases: ["/app/matrizes"],
    icon: "layers",
    group: "Pedagógico",
    permission: "curriculum.structure.view",
  },
  {
    id: "finance",
    label: "Parcelas e cobranças",
    href: "/app/financeiro",
    icon: "wallet",
    group: "Financeiro",
    module: "finance",
    permission: "finance.installment.view",
  },
  {
    // A Direção aprova descontos sem ter acesso às parcelas.
    id: "discount-approvals",
    label: "Aprovar descontos",
    href: "/app/financeiro/descontos",
    icon: "wallet",
    group: "Financeiro",
    module: "finance",
    permission: "finance.discount.approve",
  },
  {
    id: "delinquency",
    label: "Inadimplência",
    href: "/app/financeiro/inadimplencia",
    icon: "clock",
    group: "Financeiro",
    module: "finance",
    permission: "finance.delinquency.view",
  },
  {
    id: "payables",
    label: "Contas a pagar",
    href: "/app/financeiro/contas-a-pagar",
    icon: "receipt",
    group: "Financeiro",
    module: "finance",
    permission: "finance.payable.view",
  },
  {
    id: "cash-flow",
    label: "Fluxo de caixa",
    href: "/app/financeiro/fluxo-de-caixa",
    icon: "chart",
    group: "Financeiro",
    module: "finance",
    permission: "finance.cashflow.view",
  },
  {
    id: "dunning",
    label: "Régua de cobrança",
    href: "/app/financeiro/regua",
    icon: "bell",
    group: "Financeiro",
    module: "finance",
    permission: "finance.dunning.manage",
  },
  {
    id: "balances",
    label: "Importar saldos",
    href: "/app/financeiro/saldos",
    icon: "fileUp",
    group: "Financeiro",
    module: "imports",
    permission: "imports.balance.manage",
  },
  {
    id: "stock",
    label: "Estoque",
    href: "/app/almoxarifado",
    icon: "stock",
    group: "Almoxarifado",
    module: "supplies",
    permission: "supplies.stock.view",
  },
  {
    id: "supply-requests",
    label: "Requisições",
    href: "/app/almoxarifado/requisicoes",
    icon: "supplyRequest",
    group: "Almoxarifado",
    module: "supplies",
    permission: "supplies.stock.view",
  },
  {
    id: "my-supply-requests",
    label: "Pedir material",
    href: "/app/almoxarifado/pedidos",
    icon: "supplyOrder",
    group: "Almoxarifado",
    module: "supplies",
    permission: "supplies.request.create",
  },
  {
    id: "communication",
    label: "Comunicados",
    href: "/app/comunicacao",
    icon: "megaphone",
    group: "Comunicação",
    module: "communication",
    permission: "communication.announcement.view",
  },
  {
    id: "inbox",
    label: "Meus comunicados",
    href: "/app/comunicados",
    icon: "bell",
    group: "Comunicação",
    module: "communication",
  },
  {
    id: "units",
    label: "Unidades",
    href: "/app/unidades",
    icon: "building",
    group: "Escola",
    permission: "institution.unit.view",
  },
  {
    id: "rooms",
    label: "Salas",
    href: "/app/salas",
    icon: "door",
    group: "Escola",
    permission: "curriculum.room.view",
  },
  {
    id: "periods",
    label: "Períodos letivos",
    href: "/app/periodos",
    icon: "calendarRange",
    group: "Escola",
    permission: "institution.calendar.view",
  },
  {
    id: "parameters",
    label: "Parâmetros",
    href: "/app/parametros",
    icon: "settings",
    group: "Escola",
    permission: "institution.parameter.view",
  },
  {
    id: "imports",
    label: "Importação",
    href: "/app/importacao",
    icon: "fileUp",
    group: "Escola",
    module: "imports",
    permission: "imports.job.manage",
  },
  {
    id: "currentEnrollments",
    label: "Importar matrículas",
    href: "/app/importacao/matriculas",
    icon: "fileUp",
    group: "Escola",
    module: "imports",
    permission: "imports.enrollment.manage",
  },
  {
    id: "users",
    label: "Usuários",
    href: "/app/usuarios",
    icon: "userCog",
    group: "Acesso e segurança",
    permission: "access.user.view",
  },
  {
    id: "roles",
    label: "Perfis",
    href: "/app/perfis",
    icon: "shield",
    group: "Acesso e segurança",
    permission: "access.role.view",
  },
  {
    id: "support",
    label: "Acesso do suporte",
    href: "/app/suporte",
    icon: "lifebuoy",
    group: "Acesso e segurança",
    permission: "access.support_grant.manage",
  },
  {
    id: "audit",
    label: "Auditoria",
    href: "/app/auditoria",
    icon: "history",
    group: "Acesso e segurança",
    permission: "audit.entry.view",
  },
  {
    id: "privacy",
    label: "Privacidade",
    href: "/app/privacidade",
    icon: "privacy",
    group: "Acesso e segurança",
    permission: "privacy.request.manage",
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
    id: "occurrences",
    label: "Ocorrências",
    href: "/app/professor/ocorrencias",
    icon: "occurrence",
    module: "academic",
    permission: "pedagogical.occurrence.register",
  },
  {
    id: "notices",
    label: "Avisos",
    href: "/app/professor/avisos",
    icon: "bell",
    module: "communication",
  },
  {
    id: "supplies",
    label: "Material",
    href: "/app/professor/material",
    icon: "supplyOrder",
    module: "supplies",
    permission: "supplies.request.create",
  },
  {
    // Quem também gere a escola volta por aqui; o professor não vê este item.
    id: "management",
    label: "Gestão",
    href: "/app",
    icon: "home",
    module: "academic",
    permission: "academic.diary.view",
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
  {
    id: "more",
    label: "Mais",
    href: "/portal/mais",
    aliases: ["/portal/dados", "/portal/ocorrencias", "/portal/privacidade"],
    icon: "more",
  },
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

/** Perfis atendidos só pelo portal (aluno e responsável). */
export const PORTAL_ROLES: ReadonlySet<string> = new Set(["student", "guardian"]);

/** Usuário sem nenhum perfil de backoffice: o login e o `/app` levam ao portal. */
export function isPortalOnly(roles: readonly string[]): boolean {
  return roles.length > 0 && roles.every((role) => PORTAL_ROLES.has(role));
}
