import { AlertTriangle } from "lucide-react";
import type { Metadata } from "next";

import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import { Pagination } from "@/components/ui/pagination";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import { formatHours } from "@/lib/academic";
import type { components } from "@/lib/api/schema";
import { formatDate } from "@/lib/format";
import { type SearchParams, PAGE_SIZE, type Page, pageParam, pageQuery } from "@/lib/server/params";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Alertas de faltas" };

/** Alunos que atingiram um percentual do limite de faltas (HU-ACA-006, RN-ACA-009). */
export default async function AttendanceAlertsPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requireModule(access, "academic");
  requirePermission(access, "academic.diary.view");
  const filters = {};
  const page = pageParam(params);
  const data = await loadOrRedirect<Page<components["schemas"]["AttendanceAlert"]>>(
    `academic/attendance-alerts/${pageQuery(filters, page)}`,
  );
  return (
    <>
      <PageHeader
        title="Alertas de faltas"
        description="A verificação roda uma vez por dia. Os percentuais ficam em Parâmetros."
        breadcrumbs={[{ label: "Diários", href: "/app/academico" }, { label: "Alertas de faltas" }]}
      />
      {data.count === 0 ? (
        <EmptyState
          icon={AlertTriangle}
          title="Nenhum alerta"
          description="Quando um aluno se aproximar do limite de faltas, ele aparece aqui."
        />
      ) : (
        <>
          <Table caption="Alertas de faltas">
            <THead>
              <tr>
                <Th>Aluno</Th>
                <Th>Turma</Th>
                <Th>Alerta</Th>
                <Th>Faltas no dia do alerta</Th>
                <Th>Data</Th>
              </tr>
            </THead>
            <TBody>
              {data.results.map((a) => (
                <tr key={a.id}>
                  <Td>
                    <span className="font-medium">{a.student_name}</span>
                    <span className="text-text-muted block text-xs">
                      RA {a.registration_number}
                    </span>
                  </Td>
                  <Td>
                    {a.class_group_name}
                    <span className="text-text-muted block text-xs">
                      {a.unit_name} · {a.period_name}
                    </span>
                  </Td>
                  <Td>
                    <StatusBadge tone={a.threshold_pct >= 80 ? "danger" : "warning"}>
                      {`${a.threshold_pct}% do limite`}
                    </StatusBadge>
                  </Td>
                  <Td>
                    {formatHours(a.absent_hours)} de {formatHours(a.limit_hours)} horas-aula
                  </Td>
                  <Td>{formatDate(a.created_at)}</Td>
                </tr>
              ))}
            </TBody>
          </Table>
          <Pagination
            page={page}
            pageSize={PAGE_SIZE}
            total={data.count}
            href={(n) => `/app/academico/alertas${pageQuery(filters, n)}`}
          />
        </>
      )}
    </>
  );
}
