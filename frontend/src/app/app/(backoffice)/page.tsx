import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { HomeDashboard } from "@/components/dashboard/home-dashboard";
import { PageHeader } from "@/components/layout/page-header";
import { isTeacherOnly } from "@/lib/academic";
import {
  addDays,
  buildDashboard,
  type DashboardAnnouncement,
  type DashboardEvent,
  type DashboardImportJob,
  type DashboardInput,
  type DashboardPeriod,
  greeting,
  UPCOMING_DAYS,
} from "@/lib/dashboard";
import { todayIso } from "@/lib/format";
import { queryString } from "@/lib/server/params";
import { serverApiGet } from "@/lib/server/api";
import { getTenantAccess } from "@/lib/server/session";

export const metadata: Metadata = { title: "Início" };

/** Busca uma fonte do painel sem derrubar a página: falha vira aviso. */
async function load<T>(
  enabled: boolean,
  source: { label: string; path: string },
  failed: string[],
): Promise<T | null> {
  if (!enabled) return null;
  const result = await serverApiGet<T>(source.path);
  if (result.ok) return result.data;
  failed.push(source.label);
  return null;
}

function currentHour(): number {
  return Number(
    new Intl.DateTimeFormat("pt-BR", {
      hour: "numeric",
      hourCycle: "h23",
      timeZone: "America/Sao_Paulo",
    }).format(new Date()),
  );
}

/** Tela de início do backoffice: resumo acionável conforme perfil e módulos (painel da direção). */
export default async function BackofficeHomePage() {
  const access = await getTenantAccess();
  const can = (permission: string) => access.permissions.includes(permission);
  const has = (module: string) => access.modules.includes(module);
  if (has("academic") && can("academic.diary.edit") && isTeacherOnly(access.roles))
    redirect("/app/professor");
  const today = todayIso();
  const failed: string[] = [];
  const calendar = can("institution.calendar.view");
  const communication = has("communication");

  const [
    periods,
    announcements,
    inbox,
    imports,
    events,
    pendingEnrollments,
    preEnrollments,
    diaries,
    alerts,
    closings,
    results,
    unbilled,
    discountRequests,
    charges,
    delinquency,
    privacyRequests,
    personChanges,
  ] = await Promise.all([
    load<DashboardPeriod[]>(calendar, { label: "períodos", path: "institution/periods/" }, failed),
    load<DashboardAnnouncement[]>(
      communication && can("communication.announcement.view"),
      { label: "comunicados publicados", path: "communication/announcements/" },
      failed,
    ),
    load<{ unread: number; pending_ack: number }>(
      communication,
      { label: "caixa de entrada", path: "communication/inbox/summary/" },
      failed,
    ),
    load<DashboardImportJob[]>(
      has("imports") && can("imports.job.manage"),
      { label: "importações", path: "imports/jobs/" },
      failed,
    ),
    load<DashboardEvent[]>(
      calendar,
      {
        label: "calendário",
        path: `institution/events/${queryString({ date_from: today, date_to: addDays(today, UPCOMING_DAYS) })}`,
      },
      failed,
    ),
    load<{ id: string; contract_status: string | null }[]>(
      has("enrollment") && can("enrollment.enrollment.view"),
      { label: "matrículas", path: "enrollment/enrollments/?status=pending" },
      failed,
    ),
    load<{ id: string }[]>(
      has("enrollment") && can("enrollment.enrollment.manage"),
      { label: "pré-matrículas", path: "enrollment/pre-enrollments/?status=submitted" },
      failed,
    ),
    load<{ lessons_pending: number }[]>(
      has("academic") && can("academic.diary.view"),
      { label: "diários", path: "academic/sections/" },
      failed,
    ),
    load<{ enrollment_id: string; created_at: string }[]>(
      has("academic") && can("academic.diary.view"),
      { label: "alertas de faltas", path: "academic/attendance-alerts/" },
      failed,
    ),
    load<{ is_overdue: boolean }[]>(
      has("academic") && can("academic.diary.view"),
      { label: "fechamento de etapa", path: "academic/closings/" },
      failed,
    ),
    load<{ status: string; pending_total: number }[]>(
      has("academic") && can("academic.diary.view"),
      { label: "resultados finais", path: "academic/results/" },
      failed,
    ),
    load<{ total: number; ready_total: number }>(
      has("finance") && can("finance.installment.view"),
      { label: "matrículas sem parcelas", path: "finance/pending/" },
      failed,
    ),
    load<{ can_decide: boolean }[]>(
      has("finance") && can("finance.discount.approve"),
      { label: "descontos", path: "finance/discounts/?status=pending" },
      failed,
    ),
    load<{ status: string }[]>(
      has("finance") && can("finance.payment.manage"),
      { label: "cobranças", path: "finance/charges/attention/" },
      failed,
    ),
    load<NonNullable<DashboardInput["delinquency"]>>(
      has("finance") && can("finance.delinquency.view"),
      { label: "inadimplência", path: "finance/delinquency/?page_size=1" },
      failed,
    ),
    load<NonNullable<DashboardInput["privacyRequests"]>>(
      can("privacy.request.manage"),
      { label: "pedidos de titulares", path: "privacy/requests/summary/" },
      failed,
    ),
    load<NonNullable<DashboardInput["personChanges"]>>(
      can("people.person.manage"),
      { label: "alterações cadastrais", path: "people/change-requests/summary/" },
      failed,
    ),
  ]);

  const dashboard = buildDashboard({
    today,
    periods,
    announcements,
    inbox,
    imports,
    events,
    pendingEnrollments,
    preEnrollments,
    diaries,
    attendanceAlerts: alerts,
    closings,
    results,
    unbilled,
    discountRequests,
    charges,
    delinquency,
    privacyRequests,
    personChanges,
  });
  const firstName = access.display_name.split(" ")[0] ?? "";

  return (
    <>
      <PageHeader
        title={`${greeting(currentHour())}${firstName ? `, ${firstName}` : ""}`}
        description="Resumo da instituição: o que precisa de ação, indicadores e próximos eventos."
      />
      <HomeDashboard
        dashboard={dashboard}
        today={today}
        unavailable={failed}
        showEvents={calendar}
      />
    </>
  );
}
