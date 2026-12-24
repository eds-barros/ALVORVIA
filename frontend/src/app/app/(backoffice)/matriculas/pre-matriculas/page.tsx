import { Inbox } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterBar } from "@/components/ui/filter-bar";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { PRE_ENROLLMENT_STATUSES, preEnrollmentStatus } from "@/lib/enrollment";
import { formatDateTime } from "@/lib/format";
import { param, queryString, type SearchParams } from "@/lib/server/params";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Pré-matrículas" };

type Row = components["schemas"]["PreEnrollmentRow"];
type UnitOption = components["schemas"]["UnitOption"];

/** Fila de pré-matrículas enviadas pela internet, das mais antigas às mais novas (T-122). */
export default async function PreEnrollmentsPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requireModule(access, "enrollment");
  requirePermission(access, "enrollment.enrollment.manage");
  const status = "status" in params ? param(params, "status", 20) : "submitted";
  const unitId = param(params, "unit_id", 40);
  const [items, units] = await Promise.all([
    loadOrRedirect<Row[]>(`enrollment/pre-enrollments/${queryString({ status, unit_id: unitId })}`),
    loadOrRedirect<UnitOption[]>("institution/units/options/"),
  ]);
  return (
    <>
      <PageHeader
        title="Pré-matrículas"
        description="Pedidos enviados pela internet. Abra a página pública nos parâmetros da unidade."
      />
      <FilterBar clearHref="/app/matriculas/pre-matriculas">
        <label className="flex flex-col gap-1 text-sm sm:w-56">
          <span className="font-medium">Situação</span>
          <Select name="status" defaultValue={status}>
            <option value="">Todas</option>
            {PRE_ENROLLMENT_STATUSES.map((s) => (
              <option key={s.value} value={s.value}>
                {s.label}
              </option>
            ))}
          </Select>
        </label>
        <label className="flex flex-col gap-1 text-sm sm:w-56">
          <span className="font-medium">Unidade</span>
          <Select name="unit_id" defaultValue={unitId}>
            <option value="">Todas</option>
            {units.map((u) => (
              <option key={u.id} value={u.id}>
                {u.name}
              </option>
            ))}
          </Select>
        </label>
      </FilterBar>
      {items.length === 0 ? (
        <EmptyState
          icon={Inbox}
          title="Nenhuma pré-matrícula"
          description="Não há pré-matrículas com estes filtros."
        />
      ) : (
        <Table caption="Pré-matrículas">
          <THead>
            <tr>
              <Th>Aluno</Th>
              <Th>Série</Th>
              <Th>Responsável</Th>
              <Th>Situação</Th>
              <Th>Enviada em</Th>
            </tr>
          </THead>
          <TBody>
            {items.map((i) => {
              const st = preEnrollmentStatus(i.status);
              return (
                <tr key={i.id}>
                  <Td>
                    <Link
                      href={`/app/matriculas/pre-matriculas/${i.id}`}
                      className="text-link font-medium underline-offset-2 hover:underline"
                    >
                      {i.student_name}
                    </Link>
                    <span className="text-text-muted block font-mono text-xs">{i.protocol}</span>
                  </Td>
                  <Td>
                    {i.level_name}
                    <span className="text-text-muted block text-xs">
                      {i.unit_name} · {i.period_name}
                    </span>
                  </Td>
                  <Td>{i.guardian_name}</Td>
                  <Td>
                    <StatusBadge tone={st.tone}>{st.label}</StatusBadge>
                  </Td>
                  <Td>{formatDateTime(i.submitted_at)}</Td>
                </tr>
              );
            })}
          </TBody>
        </Table>
      )}
    </>
  );
}
