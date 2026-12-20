import { Users } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { ClassGroupFormDialog } from "@/components/curriculum/classes";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import { Field } from "@/components/ui/field";
import { FilterBar } from "@/components/ui/filter-bar";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { offerStatus, shiftLabel } from "@/lib/curriculum";
import { isUuid, param, queryString, type SearchParams } from "@/lib/server/params";
import { getTenantAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Turmas" };

type ClassGroup = components["schemas"]["ClassGroup"];
type OfferOptions = components["schemas"]["OfferOptions"];
type UnitOption = components["schemas"]["UnitOption"];

/** Turmas da educação básica por unidade e período (HU-CAD-007). */
export default async function ClassGroupsPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requirePermission(access, "curriculum.class.view");
  const canManage = access.permissions.includes("curriculum.class.manage");
  const units = (await loadOrRedirect<UnitOption[]>("institution/units/options/")).filter(
    (u) => u.offers_basic,
  );
  const unitParam = param(params, "unit_id", 36);
  const unitId = isUuid(unitParam) ? unitParam : (units[0]?.id ?? "");
  const periodParam = param(params, "academic_period_id", 36);
  const periodId = isUuid(periodParam) ? periodParam : "";
  const [groups, options] = unitId
    ? await Promise.all([
        loadOrRedirect<ClassGroup[]>(
          `curriculum/class-groups/${queryString({ unit_id: unitId, academic_period_id: periodId })}`,
        ),
        loadOrRedirect<OfferOptions>(`curriculum/offer-options/?unit_id=${unitId}`),
      ])
    : [[], null];
  const periods = options?.periods.filter((p) => p.education_level === "basic") ?? [];

  return (
    <>
      <PageHeader
        title="Turmas"
        description="Turmas da educação básica e suas turmas-disciplina, por unidade e período letivo."
        actions={
          canManage && options ? (
            <ClassGroupFormDialog unitId={unitId} options={options} />
          ) : undefined
        }
      />
      <FilterBar clearHref="/app/turmas">
        <Field id="filter-unit" label="Unidade" className="sm:w-56">
          {(control) => (
            <Select {...control} name="unit_id" defaultValue={unitId}>
              {units.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.name}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field id="filter-period" label="Período letivo" optional className="sm:w-56">
          {(control) => (
            <Select {...control} name="academic_period_id" defaultValue={periodId}>
              <option value="">Todos</option>
              {periods.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </Select>
          )}
        </Field>
      </FilterBar>
      {groups.length === 0 ? (
        <EmptyState
          icon={Users}
          title="Nenhuma turma encontrada"
          description={
            units.length === 0
              ? "Nenhuma unidade oferta educação básica."
              : options && (options.levels.length === 0 || periods.length === 0)
                ? "Para criar turmas, a unidade precisa de período letivo e de curso com matriz vigente."
                : "Ajuste os filtros ou crie uma nova turma."
          }
        />
      ) : (
        <Table caption="Turmas">
          <THead>
            <tr>
              <Th>Turma</Th>
              <Th>Série ou ano</Th>
              <Th>Período</Th>
              <Th>Turno</Th>
              <Th>Vagas</Th>
              <Th>Disciplinas</Th>
              <Th>Situação</Th>
            </tr>
          </THead>
          <TBody>
            {groups.map((g) => {
              const status = offerStatus(g.status);
              return (
                <tr key={g.id}>
                  <Td>
                    <Link
                      href={`/app/turmas/${g.id}`}
                      className="text-primary font-medium underline-offset-4 hover:underline"
                    >
                      {g.name}
                    </Link>
                  </Td>
                  <Td>
                    {g.level_name}
                    <span className="text-text-muted block text-xs">{g.program_name}</span>
                  </Td>
                  <Td>{g.period_name}</Td>
                  <Td>{shiftLabel(g.shift)}</Td>
                  <Td>{g.capacity}</Td>
                  <Td>{g.sections_total}</Td>
                  <Td>
                    <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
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
