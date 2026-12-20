import type { Metadata } from "next";
import { notFound } from "next/navigation";

import {
  NewCurriculumDialog,
  ProgramFormDialog,
  ProgramUnitsForm,
} from "@/components/curriculum/catalog";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { curriculumStatus, formatHours, modalityLabel, programKindLabel } from "@/lib/curriculum";
import { levelLabel } from "@/lib/institution";
import { isUuid } from "@/lib/server/params";
import { getTenantAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Curso" };

type Program = components["schemas"]["Program"];
type Curriculum = components["schemas"]["Curriculum"];
type UnitOption = components["schemas"]["UnitOption"];

/** Curso: dados, unidades que o ofertam e versões da matriz curricular. */
export default async function ProgramPage({ params }: { params: Promise<{ id: string }> }) {
  const [{ id }, access] = await Promise.all([params, getTenantAccess()]);
  requirePermission(access, "curriculum.structure.view");
  if (!isUuid(id)) notFound();
  const canManage = access.permissions.includes("curriculum.structure.manage");
  const [program, curricula, units] = await Promise.all([
    loadOrRedirect<Program>(`curriculum/programs/${id}/`),
    loadOrRedirect<Curriculum[]>(`curriculum/curricula/?program_id=${id}`),
    loadOrRedirect<UnitOption[]>("institution/units/options/"),
  ]);
  const hasDraft = curricula.some((c) => c.status === "draft");

  return (
    <>
      <PageHeader
        title={program.name}
        description={`${program.code} · ${levelLabel(program.education_level)} · ${programKindLabel(program)} · ${modalityLabel(program.modality)}`}
        breadcrumbs={[{ label: "Cursos e matrizes", href: "/app/cursos" }, { label: program.name }]}
        actions={
          canManage ? (
            <div className="flex flex-wrap gap-2">
              <ProgramFormDialog initial={program} />
              {hasDraft ? null : (
                <NewCurriculumDialog programId={program.id} level={program.education_level} />
              )}
            </div>
          ) : undefined
        }
      />
      <div className="grid gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Matrizes curriculares</CardTitle>
          </CardHeader>
          <CardContent>
            {curricula.length === 0 ? (
              <p className="text-text-muted text-sm">
                Nenhuma matriz cadastrada.
                {canManage ? " Use “Nova matriz” para criar o primeiro rascunho." : ""}
              </p>
            ) : (
              <Table caption="Versões da matriz">
                <THead>
                  <tr>
                    <Th>Matriz</Th>
                    <Th>Vigência</Th>
                    <Th>Carga obrigatória</Th>
                    <Th>Situação</Th>
                  </tr>
                </THead>
                <TBody>
                  {curricula.map((c) => {
                    const s = curriculumStatus(c.status);
                    return (
                      <tr key={c.id}>
                        <Td>
                          <a
                            href={`/app/matrizes/${c.id}`}
                            className="text-link font-medium underline-offset-2 hover:underline"
                          >
                            {c.code}
                          </a>
                          <span className="text-text-muted block text-xs">Versão {c.version}</span>
                        </Td>
                        <Td>a partir de {c.valid_from_year}</Td>
                        <Td>{formatHours(c.total_hours)}</Td>
                        <Td>
                          <StatusBadge tone={s.tone}>{s.label}</StatusBadge>
                        </Td>
                      </tr>
                    );
                  })}
                </TBody>
              </Table>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Unidades que ofertam</CardTitle>
          </CardHeader>
          <CardContent>
            <ProgramUnitsForm program={program} units={units} canManage={canManage} />
          </CardContent>
        </Card>
      </div>
    </>
  );
}
