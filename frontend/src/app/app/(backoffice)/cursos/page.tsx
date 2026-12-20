import { Layers } from "lucide-react";
import type { Metadata } from "next";

import { ProgramFormDialog } from "@/components/curriculum/catalog";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import { Field } from "@/components/ui/field";
import { FilterBar } from "@/components/ui/filter-bar";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { modalityLabel, programKindLabel } from "@/lib/curriculum";
import { EDUCATION_LEVELS, levelLabel } from "@/lib/institution";
import { isUuid, param, queryString, type SearchParams } from "@/lib/server/params";
import { getTenantAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Cursos e matrizes" };

type Program = components["schemas"]["Program"];
type UnitOption = components["schemas"]["UnitOption"];

/** Cursos (etapas da básica ou cursos superiores) e suas matrizes (HU-CAD-007, RF-CAD-013/014). */
export default async function ProgramsPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requirePermission(access, "curriculum.structure.view");
  const canManage = access.permissions.includes("curriculum.structure.manage");
  const q = param(params, "q", 80);
  const education_level = param(params, "education_level", 10);
  const unitParam = param(params, "unit_id", 36);
  const unit_id = isUuid(unitParam) ? unitParam : "";
  const [programs, units] = await Promise.all([
    loadOrRedirect<Program[]>(
      `curriculum/programs/${queryString({ q, education_level, unit_id })}`,
    ),
    loadOrRedirect<UnitOption[]>("institution/units/options/"),
  ]);
  const unitName = new Map(units.map((u) => [u.id, u.name]));

  return (
    <>
      <PageHeader
        title="Cursos e matrizes"
        description="Etapas da educação básica e cursos superiores, com as unidades que os ofertam e as matrizes curriculares."
        actions={canManage ? <ProgramFormDialog /> : undefined}
      />
      <FilterBar clearHref="/app/cursos">
        <Field id="filter-q" label="Buscar" optional className="sm:w-64">
          {(control) => (
            <Input {...control} name="q" defaultValue={q} placeholder="Código ou nome" />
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
      </FilterBar>
      {programs.length === 0 ? (
        <EmptyState
          icon={Layers}
          title="Nenhum curso encontrado"
          description={
            q || education_level || unit_id
              ? "Ajuste os filtros."
              : "Cadastre a primeira etapa ou curso para montar as matrizes curriculares."
          }
        />
      ) : (
        <Table caption="Cursos">
          <THead>
            <tr>
              <Th>Curso</Th>
              <Th>Nível</Th>
              <Th>Modalidade</Th>
              <Th>Unidades</Th>
              <Th>Matrizes</Th>
              <Th>Situação</Th>
            </tr>
          </THead>
          <TBody>
            {programs.map((p) => (
              <tr key={p.id}>
                <Td>
                  <a
                    href={`/app/cursos/${p.id}`}
                    className="text-link font-medium underline-offset-2 hover:underline"
                  >
                    {p.name}
                  </a>
                  <span className="text-text-muted block text-xs">
                    {p.code} · {programKindLabel(p)}
                  </span>
                </Td>
                <Td>{levelLabel(p.education_level)}</Td>
                <Td>{modalityLabel(p.modality)}</Td>
                <Td>
                  {p.unit_ids.length === 0
                    ? "—"
                    : p.unit_ids.map((id) => unitName.get(id) ?? "Outra unidade").join(", ")}
                </Td>
                <Td>{p.curricula_count}</Td>
                <Td>
                  <StatusBadge tone={p.is_active ? "success" : "neutral"}>
                    {p.is_active ? "Ativo" : "Inativo"}
                  </StatusBadge>
                </Td>
              </tr>
            ))}
          </TBody>
        </Table>
      )}
    </>
  );
}
