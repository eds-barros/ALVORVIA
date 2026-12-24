import { RefreshCw } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import {
  CampaignDialog,
  type CampaignPeriod,
} from "@/components/enrollment/re-enrollment-campaign";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { campaignState } from "@/lib/enrollment";
import { formatDate, todayIso } from "@/lib/format";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Rematrícula" };

type S = components["schemas"];

/** Campanhas de rematrícula por unidade (T-123). */
export default async function CampaignsPage() {
  const access = await getTenantAccess();
  requireModule(access, "enrollment");
  requirePermission(access, "enrollment.enrollment.view");
  const canManage = access.permissions.includes("enrollment.enrollment.manage");
  const [campaigns, units, periods] = await Promise.all([
    loadOrRedirect<S["Campaign"][]>("enrollment/re-enrollment-campaigns/"),
    canManage ? loadOrRedirect<S["UnitOption"][]>("institution/units/options/") : [],
    canManage ? loadOrRedirect<S["Period"][]>("institution/periods/?education_level=basic") : [],
  ]);
  const choices: CampaignPeriod[] = periods.map((p) => ({
    id: p.id,
    name: p.name,
    unit_id: p.unit_id,
    start_date: p.start_date,
    closed: p.status === "closed",
  }));
  return (
    <>
      <PageHeader
        title="Rematrícula"
        description="Janela em que os responsáveis financeiros renovam a matrícula pelo portal."
        actions={
          canManage && units.length > 0 ? (
            <CampaignDialog units={units} periods={choices} today={todayIso()} />
          ) : undefined
        }
      />
      {campaigns.length === 0 ? (
        <EmptyState
          icon={RefreshCw}
          title="Nenhuma campanha"
          description="Cadastre o próximo período letivo e as turmas dele; depois, abra a campanha."
        />
      ) : (
        <Table caption="Campanhas de rematrícula">
          <THead>
            <tr>
              <Th>Campanha</Th>
              <Th>Prazo</Th>
              <Th>Situação</Th>
              <Th>Alunos</Th>
              <Th>Pedidas</Th>
              <Th>Efetivadas</Th>
            </tr>
          </THead>
          <TBody>
            {campaigns.map((c) => {
              const st = campaignState(c.state);
              return (
                <tr key={c.id}>
                  <Td>
                    <Link
                      href={`/app/matriculas/rematricula/${c.id}`}
                      className="text-link font-medium underline-offset-2 hover:underline"
                    >
                      {c.from_period_name} → {c.to_period_name}
                    </Link>
                    <span className="text-text-muted block text-xs">{c.unit_name}</span>
                  </Td>
                  <Td>
                    {formatDate(c.opens_on)} a {formatDate(c.closes_on)}
                  </Td>
                  <Td>
                    <StatusBadge tone={st.tone}>{st.label}</StatusBadge>
                  </Td>
                  <Td>{c.summary.eligible}</Td>
                  <Td>{c.summary.requested}</Td>
                  <Td>{c.summary.confirmed}</Td>
                </tr>
              );
            })}
          </TBody>
        </Table>
      )}
    </>
  );
}
