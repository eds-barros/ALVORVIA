import { GraduationCap } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { BACKOFFICE_AREA } from "@/components/academic/diary";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterBar } from "@/components/ui/filter-bar";
import { Pagination } from "@/components/ui/pagination";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import { outcomeStatus, RESULTS_LIST, resultStatus } from "@/lib/academic";
import type { components } from "@/lib/api/schema";
import {
  isUuid,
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

export const metadata: Metadata = { title: "Resultado final" };

type Row = components["schemas"]["ClassResultRow"];
type UnitOption = components["schemas"]["UnitOption"];

/** Situação da apuração por turma, nos períodos em andamento (HU-ACA-004). */
export default async function ResultsPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requireModule(access, "academic");
  requirePermission(access, "academic.diary.view");
  const raw = param(params, "unit_id", 40);
  const unit_id = isUuid(raw) ? raw : "";
  const filters = { unit_id };
  const page = pageParam(params);
  const [units, data] = await Promise.all([
    loadOrRedirect<UnitOption[]>("institution/units/options/"),
    loadOrRedirect<Page<Row>>(`academic/results/${pageQuery(filters, page)}`),
  ]);
  return (
    <>
      <PageHeader
        title="Resultado final"
        description="Apuração por turma: frequência, notas, recuperação final e conselho."
        breadcrumbs={[BACKOFFICE_AREA.list, { label: "Resultado final" }]}
      />
      <FilterBar clearHref={RESULTS_LIST}>
        <label className="flex flex-col gap-1 text-sm sm:w-56">
          <span className="font-medium">Unidade</span>
          <Select name="unit_id" defaultValue={unit_id}>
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
          icon={GraduationCap}
          title="Nenhuma turma em andamento"
          description="Aparecem aqui as turmas dos períodos letivos em andamento."
        />
      ) : (
        <>
          <Table caption="Resultado final por turma">
            <THead>
              <tr>
                <Th>Turma</Th>
                <Th>Alunos</Th>
                <Th>Situação</Th>
                <Th>Resultados</Th>
              </tr>
            </THead>
            <TBody>
              {data.results.map((r) => {
                const status = resultStatus(r.status);
                return (
                  <tr key={r.class_group_id}>
                    <Td>
                      <Link
                        href={`${RESULTS_LIST}/${r.class_group_id}`}
                        className="text-link font-medium underline-offset-2 hover:underline"
                      >
                        {r.class_group_name}
                      </Link>
                      <span className="text-text-muted block text-xs">
                        {r.level_name} · {r.unit_name} · {r.period_name}
                      </span>
                    </Td>
                    <Td>{r.students_total}</Td>
                    <Td>
                      <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
                      {r.status === "open" ? (
                        <span className="text-text-muted block text-xs">
                          {r.pending_total > 0
                            ? `${r.pending_total} pendência(s)`
                            : "Pronto para apurar"}
                        </span>
                      ) : null}
                    </Td>
                    <Td>
                      {r.counts.length === 0
                        ? "—"
                        : r.counts
                            .map((c) => `${outcomeStatus(c.status).label}: ${c.total}`)
                            .join(" · ")}
                    </Td>
                  </tr>
                );
              })}
            </TBody>
          </Table>
          <Pagination
            page={page}
            pageSize={PAGE_SIZE}
            total={data.count}
            href={(n) => `${RESULTS_LIST}${pageQuery(filters, n)}`}
          />
        </>
      )}
    </>
  );
}
