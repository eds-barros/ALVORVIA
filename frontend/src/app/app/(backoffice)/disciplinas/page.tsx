import { BookOpen } from "lucide-react";
import type { Metadata } from "next";

import { DeleteButton, SubjectFormDialog } from "@/components/curriculum/catalog";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import { Field } from "@/components/ui/field";
import { FilterBar } from "@/components/ui/filter-bar";
import { Input } from "@/components/ui/input";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { param, queryString, type SearchParams } from "@/lib/server/params";
import { getTenantAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Disciplinas" };

type Subject = components["schemas"]["Subject"];

/** Catálogo de disciplinas, compartilhado pelas matrizes curriculares (RF-CAD-013). */
export default async function SubjectsPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requirePermission(access, "curriculum.structure.view");
  const canManage = access.permissions.includes("curriculum.structure.manage");
  const q = param(params, "q", 80);
  const subjects = await loadOrRedirect<Subject[]>(`curriculum/subjects/${queryString({ q })}`);

  return (
    <>
      <PageHeader
        title="Disciplinas"
        description="Catálogo único de disciplinas e componentes curriculares, usado por todas as matrizes."
        actions={canManage ? <SubjectFormDialog /> : undefined}
      />
      <FilterBar clearHref="/app/disciplinas">
        <Field id="filter-q" label="Buscar" optional className="sm:w-72">
          {(control) => (
            <Input {...control} name="q" defaultValue={q} placeholder="Código, nome ou área" />
          )}
        </Field>
      </FilterBar>
      {subjects.length === 0 ? (
        <EmptyState
          icon={BookOpen}
          title="Nenhuma disciplina encontrada"
          description={
            q ? "Ajuste a busca." : "Cadastre as disciplinas antes de montar as matrizes."
          }
        />
      ) : (
        <Table caption="Disciplinas">
          <THead>
            <tr>
              <Th>Código</Th>
              <Th>Nome</Th>
              <Th>Área do conhecimento</Th>
              <Th>Situação</Th>
              {canManage ? <Th>Ações</Th> : null}
            </tr>
          </THead>
          <TBody>
            {subjects.map((s) => (
              <tr key={s.id}>
                <Td className="font-mono text-sm">{s.code}</Td>
                <Td className="font-medium">{s.name}</Td>
                <Td>{s.knowledge_area || "—"}</Td>
                <Td>
                  <StatusBadge tone={s.is_active ? "success" : "neutral"}>
                    {s.is_active ? "Ativa" : "Inativa"}
                  </StatusBadge>
                </Td>
                {canManage ? (
                  <Td>
                    <span className="inline-flex items-center">
                      <SubjectFormDialog initial={s} />
                      <DeleteButton
                        path={`curriculum/subjects/${s.id}`}
                        name={s.name}
                        consequence="A disciplina sai do catálogo. Disciplina já usada em matriz não pode ser excluída; desative-a."
                      />
                    </span>
                  </Td>
                ) : null}
              </tr>
            ))}
          </TBody>
        </Table>
      )}
    </>
  );
}
