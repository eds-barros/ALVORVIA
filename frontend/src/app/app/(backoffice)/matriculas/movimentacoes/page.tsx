import { ArrowRightLeft } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterBar } from "@/components/ui/filter-bar";
import { Pagination } from "@/components/ui/pagination";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import {
  MOVEMENT_KINDS,
  MOVEMENT_STATUSES,
  movementKind,
  movementRoute,
  movementStatus,
} from "@/lib/enrollment";
import { formatDate } from "@/lib/format";
import {
  param,
  type SearchParams,
  PAGE_SIZE,
  type Page,
  pageParam,
  pageQuery,
} from "@/lib/server/params";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Movimentações" };

type Movement = components["schemas"]["Movement"];
type UnitOption = components["schemas"]["UnitOption"];

const PATH = "/app/matriculas/movimentacoes";

/** Transferências, trancamentos, reingressos e cancelamentos (HU-MAT-005, T-125). */
export default async function MovementsPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requireModule(access, "enrollment");
  requirePermission(access, "enrollment.enrollment.view");
  const kind = param(params, "kind", 20);
  const status = param(params, "status", 20);
  const unitId = param(params, "unit_id", 40);
  const filters = { kind, status, unit_id: unitId };
  const page = pageParam(params);
  const [data, units] = await Promise.all([
    loadOrRedirect<Page<Movement>>(`enrollment/movements/${pageQuery(filters, page)}`),
    loadOrRedirect<UnitOption[]>("institution/units/options/"),
  ]);
  const filtered = Boolean(kind || status || unitId);

  return (
    <>
      <PageHeader
        title="Movimentações"
        description="Histórico das matrículas efetivadas. Para registrar, abra a matrícula do aluno."
      />
      <FilterBar clearHref={PATH}>
        <label className="flex flex-col gap-1 text-sm sm:w-64">
          <span className="font-medium">Tipo</span>
          <Select name="kind" defaultValue={kind}>
            <option value="">Todos</option>
            {Object.entries(MOVEMENT_KINDS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </Select>
        </label>
        <label className="flex flex-col gap-1 text-sm sm:w-44">
          <span className="font-medium">Situação</span>
          <Select name="status" defaultValue={status}>
            <option value="">Todas</option>
            {MOVEMENT_STATUSES.map((s) => (
              <option key={s.value} value={s.value}>
                {s.label}
              </option>
            ))}
          </Select>
        </label>
        <label className="flex flex-col gap-1 text-sm sm:w-56">
          <span className="font-medium">Unidade de origem</span>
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
      {data.count === 0 ? (
        <EmptyState
          icon={ArrowRightLeft}
          title={filtered ? "Nenhuma movimentação encontrada" : "Nenhuma movimentação registrada"}
          description={
            filtered
              ? "Revise ou limpe os filtros."
              : "Transferências, trancamentos e cancelamentos aparecem aqui."
          }
        />
      ) : (
        <>
          <Table caption="Movimentações">
            <THead>
              <tr>
                <Th>Aluno</Th>
                <Th>Tipo</Th>
                <Th>Turma</Th>
                <Th>Efetivação</Th>
                <Th>Situação</Th>
                <Th>Motivo</Th>
              </tr>
            </THead>
            <TBody>
              {data.results.map((m) => {
                const st = movementStatus(m.status);
                return (
                  <tr key={m.id}>
                    <Td>
                      <Link
                        href={`/app/matriculas/${m.enrollment_id}`}
                        className="text-link font-medium underline-offset-2 hover:underline"
                      >
                        {m.student_name}
                      </Link>
                      <span className="text-text-muted block font-mono text-xs">
                        RA {m.registration_number}
                      </span>
                    </Td>
                    <Td>{movementKind(m.kind)}</Td>
                    <Td>
                      {movementRoute(m)}
                      <span className="text-text-muted block text-xs">{m.unit_name}</span>
                    </Td>
                    <Td>{formatDate(m.effective_date)}</Td>
                    <Td>
                      <StatusBadge tone={st.tone}>{st.label}</StatusBadge>
                    </Td>
                    <Td>{m.reason}</Td>
                  </tr>
                );
              })}
            </TBody>
          </Table>
          <Pagination
            page={page}
            pageSize={PAGE_SIZE}
            total={data.count}
            href={(n) => `${PATH}${pageQuery(filters, n)}`}
          />
        </>
      )}
    </>
  );
}
