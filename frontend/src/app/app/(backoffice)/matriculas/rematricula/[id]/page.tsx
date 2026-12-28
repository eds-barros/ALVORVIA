import { Users } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import {
  CampaignDialog,
  CloseCampaignButton,
} from "@/components/enrollment/re-enrollment-campaign";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent } from "@/components/ui/card";
import { CountUp } from "@/components/ui/count-up";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterBar } from "@/components/ui/filter-bar";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { campaignState, renewalSituation, SITUATIONS } from "@/lib/enrollment";
import { formatDate, todayIso } from "@/lib/format";
import { param, queryString, type SearchParams } from "@/lib/server/params";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Campanha de rematrícula" };

type Detail = components["schemas"]["CampaignDetail"];

/** Acompanhamento da campanha: totais e situação de cada aluno (T-123). */
export default async function CampaignPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<SearchParams>;
}) {
  const [access, { id }, query] = await Promise.all([getTenantAccess(), params, searchParams]);
  requireModule(access, "enrollment");
  requirePermission(access, "enrollment.enrollment.view");
  const canManage = access.permissions.includes("enrollment.enrollment.manage");
  const c = await loadOrRedirect<Detail>(`enrollment/re-enrollment-campaigns/${id}/`);
  const situation = param(query, "situation", 20);
  const students = c.students.filter((s) => !situation || s.situation === situation);
  const st = campaignState(c.state);
  const totals = [
    { label: "Alunos do período", value: c.summary.eligible },
    ...SITUATIONS.map((s) => ({
      label: s.label,
      value: c.summary[s.value as Exclude<keyof Detail["summary"], "eligible">],
    })),
  ];
  return (
    <>
      <PageHeader
        title={`${c.from_period_name} → ${c.to_period_name}`}
        description={`${c.unit_name} · ${formatDate(c.opens_on)} a ${formatDate(c.closes_on)}`}
        actions={
          canManage && c.state !== "closed" ? (
            <>
              <CampaignDialog units={[]} periods={[]} today={todayIso()} initial={c} />
              <CloseCampaignButton id={c.id} />
            </>
          ) : undefined
        }
      />
      <div className="flex flex-col gap-4">
        <div>
          <StatusBadge tone={st.tone}>{st.label}</StatusBadge>
        </div>
        <Card>
          <CardContent className="pt-5">
            <dl className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-6">
              {totals.map((t) => (
                <div key={t.label}>
                  <dt className="text-text-muted text-xs">{t.label}</dt>
                  <dd className="text-2xl font-semibold tabular-nums">
                    <CountUp value={t.value} />
                  </dd>
                </div>
              ))}
            </dl>
          </CardContent>
        </Card>
        <FilterBar clearHref={`/app/matriculas/rematricula/${c.id}`}>
          <label className="flex flex-col gap-1 text-sm sm:w-64">
            <span className="font-medium">Situação</span>
            <Select name="situation" defaultValue={situation}>
              <option value="">Todas</option>
              {SITUATIONS.map((s) => (
                <option key={s.value} value={s.value}>
                  {s.label}
                </option>
              ))}
            </Select>
          </label>
        </FilterBar>
        {students.length === 0 ? (
          <EmptyState
            icon={Users}
            title="Nenhum aluno"
            description="A lista mostra os alunos com matrícula ativa no período de origem."
          />
        ) : (
          <Table caption="Alunos da campanha">
            <THead>
              <tr>
                <Th>Aluno</Th>
                <Th>Série atual</Th>
                <Th>Rematrícula</Th>
                <Th>Ação</Th>
              </tr>
            </THead>
            <TBody>
              {students.map((s) => {
                const label = renewalSituation(s.situation);
                return (
                  <tr key={s.student_id}>
                    <Td>
                      <span className="font-medium">{s.student_name}</span>
                      <span className="text-text-muted block font-mono text-xs">
                        RA {s.registration_number}
                      </span>
                    </Td>
                    <Td>{s.level_name}</Td>
                    <Td>
                      <StatusBadge tone={label.tone}>{label.label}</StatusBadge>
                    </Td>
                    <Td>
                      {s.enrollment_id ? (
                        <Link
                          href={`/app/matriculas/${s.enrollment_id}`}
                          className="text-link underline-offset-2 hover:underline"
                          aria-label={`Abrir matrícula de ${s.student_name}`}
                        >
                          Abrir matrícula
                        </Link>
                      ) : canManage ? (
                        <Link
                          href={`/app/matriculas/nova${queryString({ q: s.registration_number })}`}
                          className="text-link underline-offset-2 hover:underline"
                          aria-label={`Rematricular ${s.student_name} pela secretaria`}
                        >
                          Rematricular
                        </Link>
                      ) : (
                        "—"
                      )}
                    </Td>
                  </tr>
                );
              })}
            </TBody>
          </Table>
        )}
      </div>
    </>
  );
}
