import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { Suspense } from "react";

import { ChartsLoading, ChartsSection } from "@/components/dashboard/charts-section";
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
    documents,
    academic,
    unbilled,
    discountRequests,
    payableRequests,
    overduePayables,
    charges,
    delinquency,
    privacyRequests,
    personChanges,
    occurrences,
    teachers,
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
    load<NonNullable<DashboardInput["pendingEnrollments"]>>(
      has("enrollment") && can("enrollment.enrollment.view"),
      { label: "matrículas", path: "enrollment/enrollments/summary/" },
      failed,
    ),
    load<{ count: number }>(
      has("enrollment") && can("enrollment.enrollment.manage"),
      { label: "pré-matrículas", path: "enrollment/pre-enrollments/?status=submitted&page_size=1" },
      failed,
    ),
    load<{ totals: { pending: number } }>(
      has("enrollment") &&
        can("enrollment.enrollment.view") &&
        can("people.person.manage") &&
        can("people.identity.view"),
      { label: "documentos a conferir", path: "enrollment/pending-documents/?page_size=1" },
      failed,
    ),
    load<NonNullable<DashboardInput["academic"]>>(
      has("academic") && can("academic.diary.view"),
      { label: "diários e resultados", path: "academic/overview/" },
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
    load<{ results: { can_decide: boolean }[] }>(
      has("finance") && can("finance.payable.approve") && can("finance.payable.view"),
      {
        label: "contas a aprovar",
        path: "finance/payables/?status=pending&page_size=100",
      },
      failed,
    ),
    load<{ totals: { overdue_count: number; overdue_amount: string } }>(
      has("finance") && can("finance.payable.manage") && can("finance.payable.view"),
      { label: "contas vencidas", path: "finance/payables/?status=overdue&page_size=1" },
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
    load<NonNullable<DashboardInput["occurrences"]>>(
      has("academic") && can("pedagogical.occurrence.manage"),
      { label: "ocorrências", path: "pedagogical/occurrences/summary/" },
      failed,
    ),
    load<{ count: number }>(
      can("people.person.view"),
      { label: "professores", path: "people/teachers/?page_size=1" },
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
    preEnrollments: preEnrollments?.count,
    documentsToReview: documents?.totals.pending,
    academic,
    unbilled,
    discountRequests,
    payableRequests: payableRequests?.results,
    overduePayables: overduePayables && {
      count: overduePayables.totals.overdue_count,
      amount: overduePayables.totals.overdue_amount,
    },
    charges,
    delinquency,
    privacyRequests,
    personChanges,
    occurrences,
    teachers: teachers?.count,
  });
  const charts = {
    academic: has("academic") && can("academic.diary.view"),
    finance: has("finance") && can("finance.delinquency.view"),
    enrollment: has("enrollment") && can("enrollment.enrollment.view"),
  };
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
        charts={
          Object.values(charts).some(Boolean) && (
            <Suspense fallback={<ChartsLoading />}>
              <ChartsSection {...charts} />
            </Suspense>
          )
        }
      />
    </>
  );
}
