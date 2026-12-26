import { ArrowRightLeft, ClipboardList, Inbox, Plus, RefreshCw, Settings } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterBar } from "@/components/ui/filter-bar";
import { Input } from "@/components/ui/input";
import { Pagination } from "@/components/ui/pagination";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import {
  contractStatus,
  ENROLLMENT_STATUSES,
  enrollmentKind,
  enrollmentStatus,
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

export const metadata: Metadata = { title: "Matrículas" };

type Enrollment = components["schemas"]["Enrollment"];
type UnitOption = components["schemas"]["UnitOption"];

/** Matrículas por unidade, período e situação (HU-MAT-002). */
export default async function EnrollmentsPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requireModule(access, "enrollment");
  requirePermission(access, "enrollment.enrollment.view");
  const canManage = access.permissions.includes("enrollment.enrollment.manage");
  const canConfigure = access.permissions.includes("enrollment.settings.manage");
  const q = param(params, "q", 100);
  const unitId = param(params, "unit_id", 40);
  const status = param(params, "status", 20);
  const filters = { q, unit_id: unitId, status };
  const page = pageParam(params);
  const [data, units] = await Promise.all([
    loadOrRedirect<Page<Enrollment>>(`enrollment/enrollments/${pageQuery(filters, page)}`),
    loadOrRedirect<UnitOption[]>("institution/units/options/"),
  ]);
  const filtered = Boolean(q || unitId || status);

  return (
    <>
      <PageHeader
        title="Matrículas"
        description="Vínculo dos alunos com unidade, período e turma, com controle de vagas."
        actions={
          <>
            <Button asChild variant="secondary">
              <Link href="/app/matriculas/movimentacoes">
                <ArrowRightLeft aria-hidden="true" />
                Movimentações
              </Link>
            </Button>
            <Button asChild variant="secondary">
              <Link href="/app/matriculas/rematricula">
                <RefreshCw aria-hidden="true" />
                Rematrícula
              </Link>
            </Button>
            {canManage ? (
              <Button asChild variant="secondary">
                <Link href="/app/matriculas/pre-matriculas">
                  <Inbox aria-hidden="true" />
                  Pré-matrículas
                </Link>
              </Button>
            ) : null}
            {canConfigure ? (
              <Button asChild variant="secondary">
                <Link href="/app/matriculas/configuracao">
                  <Settings aria-hidden="true" />
                  Exigências e contrato
                </Link>
              </Button>
            ) : null}
            {canManage ? (
              <Button asChild>
                <Link href="/app/matriculas/nova">
                  <Plus aria-hidden="true" />
                  Nova matrícula
                </Link>
              </Button>
            ) : null}
          </>
        }
      />
      <FilterBar clearHref="/app/matriculas">
        <label className="flex flex-col gap-1 text-sm sm:w-72">
          <span className="font-medium">Aluno</span>
          <Input name="q" defaultValue={q} placeholder="Nome ou RA" />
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
        <label className="flex flex-col gap-1 text-sm sm:w-44">
          <span className="font-medium">Situação</span>
          <Select name="status" defaultValue={status}>
            <option value="">Todas</option>
            {ENROLLMENT_STATUSES.map((s) => (
              <option key={s.value} value={s.value}>
                {s.label}
              </option>
            ))}
          </Select>
        </label>
      </FilterBar>
      {data.count === 0 ? (
        <EmptyState
          icon={ClipboardList}
          title={filtered ? "Nenhuma matrícula encontrada" : "Nenhuma matrícula registrada"}
          description={
            filtered
              ? "Revise a busca ou limpe os filtros."
              : "Registre a primeira matrícula para começar."
          }
        />
      ) : (
        <>
          <Table caption="Matrículas">
            <THead>
              <tr>
                <Th>Aluno</Th>
                <Th>Turma</Th>
                <Th>Período</Th>
                <Th>Tipo</Th>
                <Th>Situação</Th>
                <Th>Contrato</Th>
                <Th>Registro</Th>
              </tr>
            </THead>
            <TBody>
              {data.results.map((e) => {
                const st = enrollmentStatus(e.status);
                return (
                  <tr key={e.id}>
                    <Td>
                      <Link
                        href={`/app/matriculas/${e.id}`}
                        className="text-link font-medium underline-offset-2 hover:underline"
                      >
                        {e.student_name}
                      </Link>
                      <span className="text-text-muted block font-mono text-xs">
                        RA {e.registration_number}
                      </span>
                    </Td>
                    <Td>
                      {e.class_group_name || "—"}
                      <span className="text-text-muted block text-xs">{e.unit_name}</span>
                    </Td>
                    <Td>{e.period_name}</Td>
                    <Td>{enrollmentKind(e.kind)}</Td>
                    <Td>
                      <StatusBadge tone={st.tone}>{st.label}</StatusBadge>
                      {e.over_capacity ? (
                        <span className="text-warning block text-xs">Vaga excedente</span>
                      ) : null}
                    </Td>
                    <Td>
                      {e.contract_status ? (
                        <StatusBadge tone={contractStatus(e.contract_status).tone}>
                          {contractStatus(e.contract_status).label}
                        </StatusBadge>
                      ) : (
                        "—"
                      )}
                    </Td>
                    <Td>{formatDate(e.created_at)}</Td>
                  </tr>
                );
              })}
            </TBody>
          </Table>
          <Pagination
            page={page}
            pageSize={PAGE_SIZE}
            total={data.count}
            href={(n) => `/app/matriculas${pageQuery(filters, n)}`}
          />
        </>
      )}
    </>
  );
}
