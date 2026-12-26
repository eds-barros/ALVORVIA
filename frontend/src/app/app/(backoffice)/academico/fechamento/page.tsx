import { ClipboardCheck } from "lucide-react";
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
import { closureStatus, sectionTitle } from "@/lib/academic";
import type { components } from "@/lib/api/schema";
import { formatDate } from "@/lib/format";
import {
  isUuid,
  param,
  type SearchParams,
  PAGE_SIZE,
  pageParam,
  pageQuery,
} from "@/lib/server/params";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Fechamento de etapa" };

type ClosingPage = components["schemas"]["ClosingPage"];
type UnitOption = components["schemas"]["UnitOption"];

/** Quem já fechou a etapa e o que falta em cada diário (T-140). */
export default async function ClosingsPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requireModule(access, "academic");
  requirePermission(access, "academic.diary.view");
  const unitParam = param(params, "unit_id", 40);
  const unit_id = isUuid(unitParam) ? unitParam : "";
  const stageParam = param(params, "sequence", 2);
  const sequence = /^\d+$/.test(stageParam) ? stageParam : "";
  const onlyOpen = param(params, "situacao", 10) === "abertos";
  const filters = { unit_id, sequence, situacao: onlyOpen ? "abertos" : "" };
  const page = pageParam(params);
  const [units, data] = await Promise.all([
    loadOrRedirect<UnitOption[]>("institution/units/options/"),
    loadOrRedirect<ClosingPage>(
      `academic/closings/${pageQuery({ unit_id, sequence, only_open: onlyOpen ? "true" : "" }, page)}`,
    ),
  ]);
  return (
    <>
      <PageHeader
        title="Fechamento de etapa"
        description={
          data.sections_total > 0
            ? `${data.closed_total} de ${data.sections_total} diários fechados.`
            : "Situação de cada diário na etapa."
        }
        breadcrumbs={[BACKOFFICE_AREA.list, { label: "Fechamento de etapa" }]}
      />
      <FilterBar clearHref="/app/academico/fechamento">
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
        <label className="flex flex-col gap-1 text-sm sm:w-56">
          <span className="font-medium">Etapa</span>
          <Select name="sequence" defaultValue={sequence}>
            <option value="">A primeira em aberto</option>
            {[1, 2, 3, 4].map((n) => (
              <option key={n} value={n}>
                {`${n}ª do período`}
              </option>
            ))}
          </Select>
        </label>
        <label className="flex flex-col gap-1 text-sm sm:w-48">
          <span className="font-medium">Situação</span>
          <Select name="situacao" defaultValue={onlyOpen ? "abertos" : ""}>
            <option value="">Todas</option>
            <option value="abertos">Só não fechados</option>
          </Select>
        </label>
      </FilterBar>
      {data.count === 0 ? (
        <EmptyState
          icon={ClipboardCheck}
          title={onlyOpen && data.sections_total > 0 ? "Todos fechados" : "Nenhum diário na etapa"}
          description="Aparecem aqui os diários dos períodos em andamento, a partir do início da etapa."
        />
      ) : (
        <>
          <Table caption="Fechamento por diário">
            <THead>
              <tr>
                <Th>Turma e disciplina</Th>
                <Th>Professor</Th>
                <Th>Etapa</Th>
                <Th>Prazo</Th>
                <Th>Situação</Th>
                <Th>O que falta</Th>
              </tr>
            </THead>
            <TBody>
              {data.results.map((r) => {
                const status = closureStatus(r.status);
                return (
                  <tr key={r.section.id}>
                    <Td>
                      <Link
                        href={`${BACKOFFICE_AREA.sections}/${r.section.id}/notas?etapa=${r.stage.id}`}
                        className="text-link font-medium underline-offset-2 hover:underline"
                      >
                        {sectionTitle(r.section)}
                      </Link>
                      <span className="text-text-muted block text-xs">
                        {r.section.unit_name} · {r.section.period_name}
                      </span>
                    </Td>
                    <Td>{r.section.teacher_names.join(", ") || "Sem professor"}</Td>
                    <Td>{r.stage.name}</Td>
                    <Td>{formatDate(r.stage.entry_deadline)}</Td>
                    <Td>
                      {r.is_overdue ? (
                        <StatusBadge tone="danger">Atrasado</StatusBadge>
                      ) : (
                        <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
                      )}
                    </Td>
                    <Td>
                      {r.status === "closed" ? (
                        "—"
                      ) : r.pending.length === 0 ? (
                        "Pronto para fechar"
                      ) : (
                        <ul>
                          {r.pending.map((text) => (
                            <li key={text}>{text}</li>
                          ))}
                        </ul>
                      )}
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
            href={(n) => `/app/academico/fechamento${pageQuery(filters, n)}`}
          />
        </>
      )}
    </>
  );
}
