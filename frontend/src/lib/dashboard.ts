import type { StatusTone } from "@/components/ui/status-badge";
import type { components } from "@/lib/api/schema";
import { PENDING_DOCUMENTS } from "@/lib/enrollment";
import { formatDate, formatMoney } from "@/lib/format";

type S = components["schemas"];

/**
 * Painel da tela de início (direção e equipe): transforma os dados já expostos pela API em
 * pendências acionáveis, indicadores e próximos eventos. Função pura para facilitar os testes;
 * a página só busca o que o perfil e os módulos do usuário permitem.
 */

export interface DashboardPeriod {
  id: string;
  name: string;
  unit_name: string;
  status: string;
  start_date: string;
  end_date: string;
}

export interface DashboardAnnouncement {
  id: string;
  title: string;
  status: string;
  requires_ack: boolean;
  recipients_total: number;
  ack_total: number;
  expires_on: string | null;
}

export interface DashboardImportJob {
  id: string;
  file_name: string;
  status: string;
}

export interface DashboardEvent {
  id: string;
  title: string;
  kind: string;
  start_date: string;
  end_date: string;
  suspends_classes: boolean;
}

export interface DashboardInput {
  today: string;
  periods?: DashboardPeriod[] | null;
  announcements?: DashboardAnnouncement[] | null;
  inbox?: { unread: number; pending_ack: number } | null;
  imports?: DashboardImportJob[] | null;
  events?: DashboardEvent[] | null;
  /** Matrículas pendentes (vaga reservada, aguardando efetivação). */
  pendingEnrollments?: S["EnrollmentSummary"] | null;
  /** Professores cadastrados. */
  teachers?: number | null;
  /** Pré-matrículas online aguardando análise. */
  preEnrollments?: number | null;
  /** Pendências acadêmicas dos períodos em andamento, contadas no servidor. */
  academic?: S["AcademicOverview"] | null;
  /** Descontos acima da alçada que este usuário pode decidir. */
  discountRequests?: { can_decide: boolean }[] | null;
  /** Contas a pagar acima da alçada que este usuário pode decidir. */
  payableRequests?: { can_decide: boolean }[] | null;
  /** Contas a pagar vencidas, para quem paga. */
  overduePayables?: { count: number; amount: string } | null;
  /** Pagamentos a conferir e cobranças que falharam no gateway. */
  charges?: { status: string }[] | null;
  /** Matrículas ativas sem parcelas geradas. */
  unbilled?: { total: number; ready_total: number } | null;
  /** Parcelas vencidas das unidades do perfil; faixas de 1 a 30, 31 a 60, 61 a 90 e mais dias. */
  delinquency?: {
    amount: string;
    rate: string | null;
    count: number;
    buckets: { installments: number }[];
  } | null;
  /** Pedidos de titulares sem resposta (LGPD). */
  privacyRequests?: { running: number; overdue: number; next_due_date: string | null } | null;
  /** Ocorrências em análise e comunicadas sem ciência da família. */
  occurrences?: S["OccurrenceSummary"] | null;
  /** Documentos entregues que a Secretaria ainda não conferiu. */
  documentsToReview?: number | null;
  /** Alterações cadastrais pedidas no portal. */
  personChanges?: { pending: number; oldest_at: string | null } | null;
}

export interface ActionItem {
  key: string;
  tone: Extract<StatusTone, "danger" | "warning" | "info">;
  title: string;
  detail: string;
  href: string;
  cta: string;
}

export interface Kpi {
  key: string;
  label: string;
  /** Número ou texto pronto (dinheiro). */
  value: number | string;
  hint: string;
  href: string;
}

export interface Dashboard {
  actions: ActionItem[];
  kpis: Kpi[];
  upcoming: DashboardEvent[];
}

/** Janela de antecedência para avisar o fim de um período e para listar eventos. */
export const PERIOD_ENDING_DAYS = 15;
export const UPCOMING_DAYS = 30;
/** Alertas de faltas mais antigos que isto saem das pendências (continuam na lista). */
export const ALERT_DAYS = 7;
/** Comunicados com confirmação abaixo deste percentual entram nas pendências. */
export const ACK_ALERT_RATIO = 0.8;

const TONE_ORDER: Record<ActionItem["tone"], number> = { danger: 0, warning: 1, info: 2 };

export function addDays(iso: string, days: number): string {
  const date = new Date(`${iso}T12:00:00Z`);
  date.setUTCDate(date.getUTCDate() + days);
  return date.toISOString().slice(0, 10);
}

export function daysBetween(from: string, to: string): number {
  return Math.round((Date.parse(`${to}T12:00:00Z`) - Date.parse(`${from}T12:00:00Z`)) / 86_400_000);
}

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

function periodActions(periods: DashboardPeriod[], today: string): ActionItem[] {
  const actions: ActionItem[] = [];
  for (const p of periods) {
    const label = `${p.name} · ${p.unit_name}`;
    const href = `/app/periodos/${p.id}`;
    if (p.status === "planned" && p.start_date <= today) {
      actions.push({
        key: `period-start-${p.id}`,
        tone: "warning",
        title: `Período não iniciado: ${label}`,
        detail: "A data de início já passou e o período continua planejado.",
        href,
        cta: "Iniciar período",
      });
    } else if (p.status === "in_progress" && p.end_date < today) {
      actions.push({
        key: `period-close-${p.id}`,
        tone: "danger",
        title: `Período vencido: ${label}`,
        detail: "A data de término já passou; confira as pendências e encerre o período.",
        href,
        cta: "Encerrar período",
      });
    } else if (p.status === "in_progress") {
      const left = daysBetween(today, p.end_date);
      if (left <= PERIOD_ENDING_DAYS) {
        actions.push({
          key: `period-ending-${p.id}`,
          tone: "info",
          title: `Período termina em ${plural(left, "dia", "dias")}: ${label}`,
          detail: "Prepare o fechamento e o próximo período.",
          href,
          cta: "Ver período",
        });
      }
    }
  }
  return actions;
}

function announcementActions(items: DashboardAnnouncement[], today: string): ActionItem[] {
  const actions: ActionItem[] = [];
  const drafts = items.filter((a) => a.status === "draft");
  if (drafts.length > 0) {
    actions.push({
      key: "announcement-drafts",
      tone: "info",
      title: `${plural(drafts.length, "comunicado em rascunho", "comunicados em rascunho")}`,
      detail: drafts
        .slice(0, 3)
        .map((a) => a.title)
        .join(" · "),
      href: "/app/comunicacao",
      cta: "Revisar e publicar",
    });
  }
  for (const a of items) {
    const active = a.status === "published" && (!a.expires_on || a.expires_on >= today);
    if (!active || !a.requires_ack || a.recipients_total === 0) continue;
    const ratio = a.ack_total / a.recipients_total;
    if (ratio < ACK_ALERT_RATIO) {
      actions.push({
        key: `announcement-ack-${a.id}`,
        tone: "warning",
        title: `Confirmação baixa: ${a.title}`,
        detail: `${a.ack_total} de ${a.recipients_total} destinatários confirmaram (${Math.round(ratio * 100)}%).`,
        href: `/app/comunicacao/${a.id}`,
        cta: "Ver destinatários",
      });
    }
  }
  return actions;
}

function importActions(jobs: DashboardImportJob[]): ActionItem[] {
  return jobs.flatMap((job): ActionItem[] => {
    const href = `/app/importacao/${job.id}`;
    if (job.status === "validated")
      return [
        {
          key: `import-${job.id}`,
          tone: "warning",
          title: `Importação aguardando confirmação: ${job.file_name}`,
          detail: "Confira o relatório de validação e confirme ou cancele o lote.",
          href,
          cta: "Conferir lote",
        },
      ];
    if (job.status === "failed")
      return [
        {
          key: `import-${job.id}`,
          tone: "danger",
          title: `Importação com falha: ${job.file_name}`,
          detail: "Algumas linhas não foram gravadas; veja o relatório.",
          href,
          cta: "Ver relatório",
        },
      ];
    return [];
  });
}

export function buildDashboard(input: DashboardInput): Dashboard {
  const { today } = input;
  const actions: ActionItem[] = [];
  const kpis: Kpi[] = [];

  if (input.pendingEnrollments) {
    const { active_students: students, active_class_groups: groups } = input.pendingEnrollments;
    kpis.push(
      {
        key: "students",
        label: "Alunos matriculados",
        value: students,
        hint: "Nos períodos em andamento",
        href: "/app/matriculas?status=active",
      },
      {
        key: "class-groups",
        label: "Turmas com alunos",
        value: groups,
        hint: groups > 0 ? `Média de ${Math.round(students / groups)} por turma` : "Nenhuma ainda",
        href: "/app/turmas",
      },
    );
  }
  if (typeof input.teachers === "number") {
    kpis.push({
      key: "teachers",
      label: "Professores",
      value: input.teachers,
      hint: "Cadastrados na instituição",
      href: "/app/pessoas?role=teacher",
    });
  }
  if (input.inbox && (input.inbox.pending_ack > 0 || input.inbox.unread > 0)) {
    const { unread, pending_ack } = input.inbox;
    actions.push({
      key: "inbox",
      tone: pending_ack > 0 ? "warning" : "info",
      title:
        pending_ack > 0
          ? `${plural(pending_ack, "comunicado pede", "comunicados pedem")} sua confirmação`
          : `${plural(unread, "comunicado não lido", "comunicados não lidos")}`,
      detail: `${plural(unread, "não lido", "não lidos")} na sua caixa de entrada.`,
      href: "/app/comunicados",
      cta: "Abrir comunicados",
    });
  }
  if (input.periods) {
    actions.push(...periodActions(input.periods, today));
    kpis.push({
      key: "periods",
      label: "Períodos em andamento",
      value: input.periods.filter((p) => p.status === "in_progress").length,
      hint: plural(
        input.periods.filter((p) => p.status === "planned").length,
        "planejado",
        "planejados",
      ),
      href: "/app/periodos",
    });
  }
  if (input.announcements) {
    actions.push(...announcementActions(input.announcements, today));
    kpis.push({
      key: "announcements",
      label: "Comunicados publicados",
      value: input.announcements.filter((a) => a.status === "published").length,
      hint: plural(
        input.announcements.filter((a) => a.status === "draft").length,
        "rascunho",
        "rascunhos",
      ),
      href: "/app/comunicacao",
    });
  }
  if (input.imports) {
    actions.push(...importActions(input.imports));
    kpis.push({
      key: "imports",
      label: "Importações concluídas",
      value: input.imports.filter((j) => j.status === "completed").length,
      hint: plural(
        input.imports.filter((j) => j.status === "validated").length,
        "aguardando confirmação",
        "aguardando confirmação",
      ),
      href: "/app/importacao",
    });
  }

  const contractFailures = input.pendingEnrollments?.contracts_failed ?? 0;
  if (contractFailures > 0) {
    const only = input.pendingEnrollments?.failed_enrollment_id;
    actions.push({
      key: "contracts-failed",
      tone: "danger",
      title: plural(
        contractFailures,
        "contrato não foi enviado para assinatura",
        "contratos não foram enviados para assinatura",
      ),
      detail:
        "O provedor não respondeu após várias tentativas. Reenvie ou use a assinatura em papel.",
      href: only ? `/app/matriculas/${only}` : "/app/matriculas?status=pending",
      cta: "Resolver",
    });
  }
  if (input.preEnrollments) {
    const total = input.preEnrollments;
    actions.push({
      key: "pre-enrollments",
      tone: "warning",
      title: plural(total, "pré-matrícula em análise", "pré-matrículas em análise"),
      detail: "Famílias aguardam resposta. Converta em matrícula ou recuse.",
      href: "/app/matriculas/pre-matriculas",
      cta: "Analisar",
    });
  }
  if (input.pendingEnrollments?.pending) {
    const total = input.pendingEnrollments.pending;
    actions.push({
      key: "enrollments-pending",
      tone: "warning",
      title: plural(
        total,
        "matrícula pendente de efetivação",
        "matrículas pendentes de efetivação",
      ),
      detail: "As vagas estão reservadas; confira os dados e efetive ou cancele.",
      href: "/app/matriculas?status=pending",
      cta: "Ver matrículas",
    });
  }

  if (input.documentsToReview) {
    actions.push({
      key: "documents-review",
      tone: "warning",
      title: plural(input.documentsToReview, "documento a conferir", "documentos a conferir"),
      detail: "A família já entregou. Confira ou recuse com o motivo.",
      href: `${PENDING_DOCUMENTS}?situation=pending`,
      cta: "Conferir",
    });
  }

  const flagged = input.academic?.students_flagged ?? 0;
  if (flagged > 0) {
    actions.push({
      key: "attendance-alerts",
      tone: "danger",
      title: plural(flagged, "aluno perto do limite de faltas", "alunos perto do limite de faltas"),
      detail: `Alertas dos últimos ${ALERT_DAYS} dias. Procure a família.`,
      href: "/app/academico/alertas",
      cta: "Ver alunos",
    });
  }
  const missing = input.academic?.lessons_pending ?? 0;
  if (missing > 0) {
    actions.push({
      key: "attendance-missing",
      tone: "warning",
      title: plural(missing, "aula sem chamada", "aulas sem chamada"),
      detail: "O professor registrou a aula, mas não salvou a chamada.",
      href: "/app/academico",
      cta: "Ver diários",
    });
  }

  const { open: toAnalyze = 0, late: noAnswer = 0 } = input.occurrences ?? {};
  if (toAnalyze > 0) {
    actions.push({
      key: "occurrences-open",
      tone: "warning",
      title: plural(toAnalyze, "ocorrência em análise", "ocorrências em análise"),
      detail: "Defina a medida e comunique a família, ou arquive.",
      href: "/app/ocorrencias?status=open",
      cta: "Analisar",
    });
  }
  if (noAnswer > 0) {
    actions.push({
      key: "occurrences-late",
      tone: "warning",
      title: plural(noAnswer, "ocorrência sem ciência", "ocorrências sem ciência") + " no prazo",
      detail: "O responsável ainda não confirmou a leitura. Procure a família.",
      href: "/app/ocorrencias?status=late",
      cta: "Ver ocorrências",
    });
  }

  const overdue = input.academic?.closings_overdue ?? 0;
  if (overdue > 0) {
    actions.push({
      key: "closings-overdue",
      tone: "danger",
      title: plural(overdue, "diário com fechamento atrasado", "diários com fechamento atrasado"),
      detail: "O prazo de lançamento da etapa terminou e o diário continua aberto.",
      href: "/app/academico/fechamento?situacao=abertos",
      cta: "Ver o que falta",
    });
  }

  const toCompute = input.academic?.results_to_compute ?? 0;
  if (toCompute > 0) {
    actions.push({
      key: "results-compute",
      tone: "info",
      title: plural(
        toCompute,
        "turma pronta para apurar o resultado",
        "turmas prontas para apurar o resultado",
      ),
      detail: "Todas as etapas estão fechadas.",
      href: "/app/academico/resultados",
      cta: "Ver resultados",
    });
  }
  const toDecide = (input.discountRequests ?? []).filter((d) => d.can_decide).length;
  if (toDecide > 0) {
    actions.push({
      key: "discount-approvals",
      tone: "warning",
      title: plural(toDecide, "desconto aguardando aprovação", "descontos aguardando aprovação"),
      detail: "Passam do limite que o Financeiro pode conceder sozinho.",
      href: "/app/financeiro/descontos?status=pending",
      cta: "Decidir",
    });
  }
  const payables = (input.payableRequests ?? []).filter((p) => p.can_decide).length;
  if (payables > 0) {
    actions.push({
      key: "payable-approvals",
      tone: "warning",
      title: plural(payables, "conta aguardando aprovação", "contas aguardando aprovação"),
      detail: "O Financeiro só pode pagar depois da sua decisão.",
      href: "/app/financeiro/contas-a-pagar?status=pending",
      cta: "Decidir",
    });
  }
  const { count: late = 0, amount: lateAmount = "0" } = input.overduePayables ?? {};
  if (late > 0) {
    actions.push({
      key: "payables-overdue",
      tone: "danger",
      title: plural(late, "conta a pagar vencida", "contas a pagar vencidas"),
      detail: `Somam ${formatMoney(lateAmount)}, sem multa e juros.`,
      href: "/app/financeiro/contas-a-pagar?status=overdue",
      cta: "Ver contas",
    });
  }
  const toReview = (input.charges ?? []).filter((c) => c.status === "review").length;
  if (toReview > 0) {
    actions.push({
      key: "charges-review",
      tone: "danger",
      title: plural(toReview, "pagamento a conferir", "pagamentos a conferir"),
      detail: "O dinheiro entrou no gateway, mas a parcela não teve baixa automática.",
      href: "/app/financeiro/cobrancas",
      cta: "Conferir",
    });
  }
  const chargeFailures = (input.charges ?? []).filter((c) => c.status === "failed").length;
  if (chargeFailures > 0) {
    actions.push({
      key: "charges-failed",
      tone: "warning",
      title: plural(chargeFailures, "cobrança não foi emitida", "cobranças não foram emitidas"),
      detail: "A família ainda não tem boleto nem PIX para pagar.",
      href: "/app/financeiro/cobrancas",
      cta: "Resolver",
    });
  }
  if (input.delinquency) {
    const { amount, rate, count, buckets } = input.delinquency;
    const href = "/app/financeiro/inadimplencia";
    const people = plural(count, "responsável", "responsáveis");
    kpis.push({
      key: "delinquency",
      label: "Em atraso",
      value: formatMoney(amount),
      hint:
        rate === null
          ? people
          : `${people} · ${Number(rate).toLocaleString("pt-BR")}% do que venceu em 12 meses`,
      href,
    });
    const old = buckets.slice(1).reduce((sum, b) => sum + b.installments, 0);
    if (old > 0) {
      actions.push({
        key: "delinquency",
        tone: "warning",
        title: plural(old, "parcela vencida", "parcelas vencidas") + " há mais de 30 dias",
        detail: "Veja quem são os responsáveis e combine o contato.",
        href,
        cta: "Ver responsáveis",
      });
    }
  }
  if (input.unbilled && input.unbilled.total > 0) {
    const { total, ready_total: ready } = input.unbilled;
    actions.push({
      key: "finance-unbilled",
      tone: "warning",
      title: plural(total, "matrícula sem parcelas", "matrículas sem parcelas"),
      detail:
        ready > 0
          ? `${plural(ready, "já tem plano e pode", "já têm plano e podem")} gerar a cobrança.`
          : "Falta criar o plano de pagamento da série.",
      href: "/app/financeiro/pendentes",
      cta: "Ver matrículas",
    });
  }
  if (input.personChanges && input.personChanges.pending > 0) {
    const { pending, oldest_at: oldest } = input.personChanges;
    actions.push({
      key: "person-changes",
      tone: "warning",
      title: plural(pending, "alteração cadastral a conferir", "alterações cadastrais a conferir"),
      detail: `Pedidas no portal. A mais antiga é de ${formatDate(oldest)}.`,
      href: "/app/pessoas/alteracoes",
      cta: "Conferir",
    });
  }
  if (input.privacyRequests && input.privacyRequests.running > 0) {
    const { running, overdue: late, next_due_date: due } = input.privacyRequests;
    actions.push({
      key: "privacy-requests",
      tone: late > 0 ? "danger" : "warning",
      title:
        late > 0
          ? plural(late, "pedido de titular fora do prazo", "pedidos de titular fora do prazo")
          : plural(running, "pedido de titular em aberto", "pedidos de titular em aberto"),
      detail:
        late > 0
          ? "Responda o quanto antes: o titular aguarda uma posição da escola."
          : `O próximo prazo vence em ${formatDate(due)}.`,
      href: late > 0 ? "/app/privacidade?status=overdue" : "/app/privacidade",
      cta: "Atender",
    });
  }
  const toPublish = input.academic?.results_to_publish ?? 0;
  if (toPublish > 0) {
    actions.push({
      key: "results-publish",
      tone: "warning",
      title: plural(toPublish, "resultado por publicar", "resultados por publicar"),
      detail: "As famílias só veem o resultado final depois da publicação.",
      href: "/app/academico/resultados",
      cta: "Ver resultados",
    });
  }

  const limit = addDays(today, UPCOMING_DAYS);
  const upcoming = (input.events ?? [])
    .filter((e) => e.end_date >= today && e.start_date <= limit)
    .sort((a, b) => a.start_date.localeCompare(b.start_date));
  if (input.events) {
    kpis.push({
      key: "events",
      label: `Eventos nos próximos ${UPCOMING_DAYS} dias`,
      value: upcoming.length,
      hint: plural(
        upcoming.filter((e) => e.suspends_classes).length,
        "suspende aulas",
        "suspendem aulas",
      ),
      href: "/app/calendario",
    });
  }

  actions.sort((a, b) => TONE_ORDER[a.tone] - TONE_ORDER[b.tone]);
  return { actions, kpis, upcoming };
}

/** Texto relativo do evento em relação a hoje ("Hoje", "Amanhã", "Em 5 dias", "Em andamento"). */
export function relativeDay(today: string, start: string): string {
  const diff = daysBetween(today, start);
  if (diff < 0) return "Em andamento";
  if (diff === 0) return "Hoje";
  if (diff === 1) return "Amanhã";
  return `Em ${diff} dias`;
}

/** Saudação conforme a hora local (America/Sao_Paulo). */
export function greeting(hour: number): string {
  if (hour < 12) return "Bom dia";
  if (hour < 18) return "Boa tarde";
  return "Boa noite";
}
