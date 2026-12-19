import { CalendarRange } from "lucide-react";
import type { Metadata } from "next";

import { PeriodFormDialog } from "@/components/institution/periods";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import { Field } from "@/components/ui/field";
import { FilterBar } from "@/components/ui/filter-bar";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { formatDate } from "@/lib/format";
import {
  EDUCATION_LEVELS,
  levelLabel,
  PERIOD_STATUSES,
  periodKindLabel,
  periodStatus,
} from "@/lib/institution";
import { isUuid, param, queryString, type SearchParams } from "@/lib/server/params";
import { getTenantAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Períodos letivos" };

type Period = components["schemas"]["Period"];
type UnitOption = components["schemas"]["UnitOption"];

/** Anos letivos e semestres por unidade e nível de ensino (HU-NUC-002). */
export default async function PeriodsPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requirePermission(access, "institution.calendar.view");
  const canManage = access.permissions.includes("institution.calendar.manage");
  const unitParam = param(params, "unit_id", 36);
  const unit_id = isUuid(unitParam) ? unitParam : "";
  const education_level = param(params, "education_level", 10);
  const status = param(params, "status", 12);
  const [periods, units] = await Promise.all([
    loadOrRedirect<Period[]>(
      `institution/periods/${queryString({ unit_id, education_level, status })}`,
    ),
    loadOrRedirect<UnitOption[]>("institution/units/options/"),
  ]);

  return (
    <>
      <PageHeader
        title="Períodos letivos"
        description="Datas, situação e dias da semana letivos de cada período."
        actions={canManage ? <PeriodFormDialog units={units} /> : undefined}
      />
      <FilterBar clearHref="/app/periodos">
        <Field id="filter-unit" label="Unidade" optional className="sm:w-56">
          {(control) => (
            <Select {...control} name="unit_id" defaultValue={unit_id}>
              <option value="">Todas</option>
              {units.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.name}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field id="filter-level" label="Nível" optional className="sm:w-48">
          {(control) => (
            <Select {...control} name="education_level" defaultValue={education_level}>
              <option value="">Todos</option>
              {EDUCATION_LEVELS.map((l) => (
                <option key={l.value} value={l.value}>
                  {l.label}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field id="filter-status" label="Situação" optional className="sm:w-44">
          {(control) => (
            <Select {...control} name="status" defaultValue={status}>
              <option value="">Todas</option>
              {PERIOD_STATUSES.map((s) => (
                <option key={s.value} value={s.value}>
                  {s.label}
                </option>
              ))}
            </Select>
          )}
        </Field>
      </FilterBar>
      {periods.length === 0 ? (
        <EmptyState
          icon={CalendarRange}
          title="Nenhum período encontrado"
          description={
            units.length === 0
              ? "Cadastre uma unidade antes de criar períodos letivos."
              : "Ajuste os filtros ou cadastre um novo período."
          }
        />
      ) : (
        <Table caption="Períodos letivos">
          <THead>
            <tr>
              <Th>Período</Th>
              <Th>Unidade</Th>
              <Th>Nível</Th>
              <Th>Datas</Th>
              <Th>Situação</Th>
            </tr>
          </THead>
          <TBody>
            {periods.map((p) => {
              const s = periodStatus(p.status);
              return (
                <tr key={p.id}>
                  <Td>
                    <a
                      href={`/app/periodos/${p.id}`}
                      className="text-link font-medium underline-offset-2 hover:underline"
                    >
                      {p.name}
                    </a>
                    <span className="text-text-muted block text-xs">{periodKindLabel(p.kind)}</span>
                  </Td>
                  <Td>{p.unit_name}</Td>
                  <Td>{levelLabel(p.education_level)}</Td>
                  <Td>
                    {formatDate(p.start_date)} a {formatDate(p.end_date)}
                  </Td>
                  <Td>
                    <StatusBadge tone={s.tone}>{s.label}</StatusBadge>
                  </Td>
                </tr>
              );
            })}
          </TBody>
        </Table>
      )}
    </>
  );
}
