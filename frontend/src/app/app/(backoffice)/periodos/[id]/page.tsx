import type { Metadata } from "next";
import { notFound } from "next/navigation";

import {
  GradingPeriods,
  PeriodFormDialog,
  PeriodStatusActions,
} from "@/components/institution/periods";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { CountUp } from "@/components/ui/count-up";
import { InlineAlert } from "@/components/ui/inline-alert";
import { StatusBadge } from "@/components/ui/status-badge";
import type { components } from "@/lib/api/schema";
import { formatDate } from "@/lib/format";
import { levelLabel, periodKindLabel, periodStatus, weekdaysLabel } from "@/lib/institution";
import { isUuid } from "@/lib/server/params";
import { getTenantAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Período letivo" };

type Period = components["schemas"]["PeriodDetail"];
type SchoolDays = components["schemas"]["SchoolDays"];
type UnitOption = components["schemas"]["UnitOption"];

const hours = (value: string) => value.replace(/\.00$/, "").replace(".", ",");

/** Período letivo: etapas, situação e dias letivos com alerta de mínimo (RN-NUC-002/003/004). */
export default async function PeriodPage({ params }: { params: Promise<{ id: string }> }) {
  const [{ id }, access] = await Promise.all([params, getTenantAccess()]);
  requirePermission(access, "institution.calendar.view");
  if (!isUuid(id)) notFound();
  const canManage = access.permissions.includes("institution.calendar.manage");
  const canReopen = access.permissions.includes("institution.period.reopen");
  const [period, summary, units] = await Promise.all([
    loadOrRedirect<Period>(`institution/periods/${id}/`),
    loadOrRedirect<SchoolDays>(`institution/periods/${id}/school-days/`),
    canManage
      ? loadOrRedirect<UnitOption[]>("institution/units/options/")
      : Promise.resolve([] as UnitOption[]),
  ]);
  const status = periodStatus(period.status);
  const editable = canManage && period.status !== "closed";

  return (
    <>
      <PageHeader
        title={`Período ${period.name}`}
        description={`${period.unit_name} · ${levelLabel(period.education_level)}`}
        breadcrumbs={[{ label: "Períodos letivos", href: "/app/periodos" }, { label: period.name }]}
        actions={
          canManage ? (
            <div className="flex flex-wrap gap-2">
              {editable ? <PeriodFormDialog units={units} initial={period} /> : null}
              <PeriodStatusActions
                periodId={period.id}
                status={period.status}
                canReopen={canReopen}
              />
            </div>
          ) : undefined
        }
      />
      <div className="flex flex-col gap-6">
        {summary.below_minimum ? (
          <InlineAlert tone="warning" title="Calendário abaixo do mínimo">
            {summary.deficit_days > 0
              ? `Faltam ${summary.deficit_days} dia(s) letivo(s) para o mínimo de ${summary.min_school_days}.`
              : null}{" "}
            {Number(summary.deficit_hours) > 0
              ? `Faltam ${hours(summary.deficit_hours)} h para a carga mínima de ${summary.min_hours} h.`
              : null}{" "}
            Os mínimos são parâmetros da instituição (A VALIDAR — AV-02).
          </InlineAlert>
        ) : null}
        <div className="grid gap-4 md:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Dados do período</CardTitle>
            </CardHeader>
            <CardContent>
              <dl className="grid gap-3 text-sm sm:grid-cols-2">
                <div>
                  <dt className="text-text-muted">Situação</dt>
                  <dd>
                    <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
                  </dd>
                </div>
                <div>
                  <dt className="text-text-muted">Periodicidade</dt>
                  <dd>{periodKindLabel(period.kind)}</dd>
                </div>
                <div>
                  <dt className="text-text-muted">Datas</dt>
                  <dd>
                    {formatDate(period.start_date)} a {formatDate(period.end_date)}
                  </dd>
                </div>
                <div>
                  <dt className="text-text-muted">Dias letivos da semana</dt>
                  <dd>{weekdaysLabel(period.school_weekdays)}</dd>
                </div>
              </dl>
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>Dias letivos e carga prevista</CardTitle>
            </CardHeader>
            <CardContent>
              <dl className="grid gap-3 text-sm sm:grid-cols-2">
                <div>
                  <dt className="text-text-muted">Dias letivos</dt>
                  <dd className="text-lg font-semibold tabular-nums">
                    <CountUp value={summary.school_days} />
                  </dd>
                </div>
                <div>
                  <dt className="text-text-muted">Mínimo exigido</dt>
                  <dd>{summary.min_school_days ?? "Não definido"}</dd>
                </div>
                <div>
                  <dt className="text-text-muted">Carga horária prevista</dt>
                  <dd className="text-lg font-semibold tabular-nums">
                    <CountUp value={`${hours(summary.expected_hours)} h`} />
                  </dd>
                </div>
                <div>
                  <dt className="text-text-muted">Horas por dia</dt>
                  <dd>{hours(summary.daily_hours)} h</dd>
                </div>
              </dl>
              <p className="text-text-muted mt-3 text-xs">
                Calculado pelos dias da semana letivos, menos feriados, recessos e dias não letivos,
                mais os dias letivos extras do calendário.
              </p>
            </CardContent>
          </Card>
        </div>
        <GradingPeriods periodId={period.id} items={period.grading_periods} canManage={editable} />
      </div>
    </>
  );
}
