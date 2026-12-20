import { BookOpen } from "lucide-react";
import type { Metadata } from "next";

import { SectionFormDialog } from "@/components/curriculum/classes";
import { SectionsTable } from "@/components/curriculum/sections-table";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import { Field } from "@/components/ui/field";
import { FilterBar } from "@/components/ui/filter-bar";
import { Select } from "@/components/ui/select";
import type { components } from "@/lib/api/schema";
import { isUuid, param, queryString, type SearchParams } from "@/lib/server/params";
import { getTenantAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Ofertas de disciplinas" };

type Section = components["schemas"]["Section"];
type OfferOptions = components["schemas"]["OfferOptions"];
type UnitOption = components["schemas"]["UnitOption"];

/** Ofertas de disciplinas do ensino superior por unidade e período (ADR-0014). */
export default async function OffersPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requirePermission(access, "curriculum.class.view");
  const canManage = access.permissions.includes("curriculum.class.manage");
  const units = (await loadOrRedirect<UnitOption[]>("institution/units/options/")).filter(
    (u) => u.offers_higher,
  );
  const unitParam = param(params, "unit_id", 36);
  const unitId = isUuid(unitParam) ? unitParam : (units[0]?.id ?? "");
  const periodParam = param(params, "academic_period_id", 36);
  const periodId = isUuid(periodParam) ? periodParam : "";
  const [sections, options] = unitId
    ? await Promise.all([
        loadOrRedirect<Section[]>(
          `curriculum/sections/${queryString({ unit_id: unitId, academic_period_id: periodId, standalone: "true" })}`,
        ),
        loadOrRedirect<OfferOptions>(`curriculum/offer-options/?unit_id=${unitId}`),
      ])
    : [[], null];
  const periods = options?.periods.filter((p) => p.education_level === "higher") ?? [];

  return (
    <>
      <PageHeader
        title="Ofertas de disciplinas"
        description="Turmas-disciplina do ensino superior, com vagas, sala e professores."
        actions={
          canManage && options ? <SectionFormDialog unitId={unitId} options={options} /> : undefined
        }
      />
      <FilterBar clearHref="/app/ofertas">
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
      {sections.length === 0 ? (
        <EmptyState
          icon={BookOpen}
          title="Nenhuma oferta encontrada"
          description={
            units.length === 0
              ? "Nenhuma unidade oferta ensino superior."
              : "Ajuste os filtros ou crie uma nova oferta."
          }
        />
      ) : (
        <SectionsTable
          sections={sections}
          caption="Ofertas de disciplinas"
          options={canManage ? options : null}
          unitId={unitId}
        />
      )}
    </>
  );
}
