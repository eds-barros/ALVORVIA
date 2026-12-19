import type { Metadata } from "next";

import { ParameterTable } from "@/components/institution/parameters";
import { PageHeader } from "@/components/layout/page-header";
import { Field } from "@/components/ui/field";
import { FilterBar } from "@/components/ui/filter-bar";
import { Select } from "@/components/ui/select";
import type { components } from "@/lib/api/schema";
import { isUuid, param, queryString, type SearchParams } from "@/lib/server/params";
import { getTenantAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Parâmetros" };

type Parameter = components["schemas"]["Parameter"];
type Unit = components["schemas"]["Unit"];

/** Parâmetros da instituição e sobrescritas por unidade (RF-NUC-006, HU-NUC-004). */
export default async function ParametersPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requirePermission(access, "institution.parameter.view");
  const canManage = access.permissions.includes("institution.parameter.manage");
  const canListUnits = access.permissions.includes("institution.unit.view");
  const unitParam = param(params, "unit_id", 36);
  const unit_id = isUuid(unitParam) ? unitParam : "";
  const [parameters, units] = await Promise.all([
    loadOrRedirect<Parameter[]>(`institution/parameters/${queryString({ unit_id })}`),
    canListUnits ? loadOrRedirect<Unit[]>("institution/units/") : Promise.resolve([] as Unit[]),
  ]);
  const unit = units.find((u) => u.id === unit_id);
  const scopeLabel = unit ? `a unidade ${unit.name}` : "toda a instituição";

  return (
    <>
      <PageHeader
        title="Parâmetros"
        description="Regras do regimento ajustáveis sem alterar o sistema. O valor da unidade prevalece sobre o da instituição, que prevalece sobre o padrão."
      />
      {units.length > 0 ? (
        <FilterBar clearHref="/app/parametros">
          <Field id="filter-scope" label="Escopo" className="sm:w-64">
            {(control) => (
              <Select {...control} name="unit_id" defaultValue={unit_id}>
                <option value="">Toda a instituição</option>
                {units.map((u) => (
                  <option key={u.id} value={u.id}>
                    Unidade {u.name}
                  </option>
                ))}
              </Select>
            )}
          </Field>
        </FilterBar>
      ) : null}
      <ParameterTable
        parameters={parameters}
        unitId={unit ? unit.id : null}
        scopeLabel={scopeLabel}
        canManage={canManage}
      />
    </>
  );
}
