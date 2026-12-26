import {
  AlertTriangle,
  BookOpen,
  ClipboardCheck,
  GraduationCap,
  SlidersHorizontal,
} from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { BACKOFFICE_AREA } from "@/components/academic/diary";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterBar } from "@/components/ui/filter-bar";
import { Pagination } from "@/components/ui/pagination";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import { sectionTitle, type DiarySection } from "@/lib/academic";
import type { components } from "@/lib/api/schema";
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

export const metadata: Metadata = { title: "Diários" };

type UnitOption = components["schemas"]["UnitOption"];
type Period = components["schemas"]["Period"];

/** Acompanhamento dos diários pela Coordenação (T-140). */
export default async function DiariesPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requireModule(access, "academic");
  requirePermission(access, "academic.diary.view");
  const unitId = param(params, "unit_id", 40);
  const [units, periods] = await Promise.all([
    loadOrRedirect<UnitOption[]>("institution/units/options/"),
    access.permissions.includes("institution.calendar.view")
      ? loadOrRedirect<Period[]>("institution/periods/")
      : Promise.resolve([]),
  ]);
  const periodId = param(params, "period_id", 40);
  const filters = { unit_id: unitId, period_id: periodId };
  const page = pageParam(params);
  const data = await loadOrRedirect<Page<DiarySection>>(
    `academic/sections/${pageQuery({ unit_id: unitId, academic_period_id: periodId }, page)}`,
  );
  return (
    <>
      <PageHeader
        title="Diários"
        description="Aulas registradas e chamadas pendentes por turma e disciplina."
        actions={
          <>
            <Button asChild variant="secondary">
              <Link href="/app/academico/alertas">
                <AlertTriangle aria-hidden="true" />
                Alertas de faltas
              </Link>
            </Button>
            {access.permissions.includes("academic.grading.manage") ? (
              <Button asChild variant="secondary">
                <Link href="/app/academico/avaliacao">
                  <SlidersHorizontal aria-hidden="true" />
                  Sistemas de avaliação
                </Link>
              </Button>
            ) : null}
            <Button asChild variant="secondary">
              <Link href="/app/academico/fechamento">
                <ClipboardCheck aria-hidden="true" />
                Fechamento de etapa
              </Link>
            </Button>
            <Button asChild variant="secondary">
              <Link href="/app/academico/resultados">
                <GraduationCap aria-hidden="true" />
                Resultado final
              </Link>
            </Button>
          </>
        }
      />
      <FilterBar clearHref="/app/academico">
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
        <label className="flex flex-col gap-1 text-sm sm:w-72">
          <span className="font-medium">Período letivo</span>
          <Select name="period_id" defaultValue={periodId}>
            <option value="">Em andamento</option>
            {periods.map((p) => (
              <option key={p.id} value={p.id}>
                {`${p.name} · ${p.unit_name}`}
              </option>
            ))}
          </Select>
        </label>
      </FilterBar>
      {data.count === 0 ? (
        <EmptyState
          icon={BookOpen}
          title="Nenhum diário encontrado"
          description="Os diários aparecem quando há turmas com disciplinas no período escolhido."
        />
      ) : (
        <>
          <Table caption="Diários">
            <THead>
              <tr>
                <Th>Turma e disciplina</Th>
                <Th>Professor</Th>
                <Th>Alunos</Th>
                <Th>Aulas</Th>
                <Th>Última aula</Th>
                <Th>Chamada</Th>
              </tr>
            </THead>
            <TBody>
              {data.results.map((s) => (
                <tr key={s.id}>
                  <Td>
                    <Link
                      href={`${BACKOFFICE_AREA.sections}/${s.id}`}
                      className="text-link font-medium underline-offset-2 hover:underline"
                    >
                      {sectionTitle(s)}
                    </Link>
                    <span className="text-text-muted block text-xs">
                      {s.unit_name} · {s.period_name}
                    </span>
                  </Td>
                  <Td>{s.teacher_names.join(", ") || "Sem professor"}</Td>
                  <Td>{s.students_total}</Td>
                  <Td>{s.lessons_total}</Td>
                  <Td>{formatDate(s.last_lesson_date)}</Td>
                  <Td>
                    {s.lessons_pending > 0 ? (
                      <StatusBadge tone="warning">{`${s.lessons_pending} pendente(s)`}</StatusBadge>
                    ) : s.lessons_total > 0 ? (
                      <StatusBadge tone="success">Em dia</StatusBadge>
                    ) : (
                      <StatusBadge tone="neutral">Sem aulas</StatusBadge>
                    )}
                  </Td>
                </tr>
              ))}
            </TBody>
          </Table>
          <Pagination
            page={page}
            pageSize={PAGE_SIZE}
            total={data.count}
            href={(n) => `/app/academico${pageQuery(filters, n)}`}
          />
        </>
      )}
    </>
  );
}
