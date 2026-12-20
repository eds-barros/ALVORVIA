import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { ClassGroupActions, ClassGroupFormDialog } from "@/components/curriculum/classes";
import { SectionsTable } from "@/components/curriculum/sections-table";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { StatusBadge } from "@/components/ui/status-badge";
import type { components } from "@/lib/api/schema";
import { offerStatus, shiftLabel } from "@/lib/curriculum";
import { isUuid } from "@/lib/server/params";
import { getTenantAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Turma" };

type ClassGroupDetail = components["schemas"]["ClassGroupDetail"];
type OfferOptions = components["schemas"]["OfferOptions"];

/** Turma: dados, turmas-disciplina geradas da matriz e alocação de professores. */
export default async function ClassGroupPage({ params }: { params: Promise<{ id: string }> }) {
  const [{ id }, access] = await Promise.all([params, getTenantAccess()]);
  requirePermission(access, "curriculum.class.view");
  if (!isUuid(id)) notFound();
  const group = await loadOrRedirect<ClassGroupDetail>(`curriculum/class-groups/${id}/`);
  const canManage =
    access.permissions.includes("curriculum.class.manage") && group.status !== "closed";
  const options = canManage
    ? await loadOrRedirect<OfferOptions>(`curriculum/offer-options/?unit_id=${group.unit_id}`)
    : null;
  const status = offerStatus(group.status);

  return (
    <>
      <PageHeader
        title={`Turma ${group.name}`}
        description={`${group.program_name} — ${group.level_name} · ${group.period_name}`}
        actions={
          options ? (
            <span className="inline-flex flex-wrap gap-2">
              <ClassGroupFormDialog unitId={group.unit_id} options={options} initial={group} />
              <ClassGroupActions group={group} />
            </span>
          ) : undefined
        }
      />
      <Card>
        <CardHeader>
          <CardTitle>Dados da turma</CardTitle>
        </CardHeader>
        <CardContent>
          <dl className="grid gap-4 text-sm sm:grid-cols-4">
            <div>
              <dt className="text-text-muted">Situação</dt>
              <dd>
                <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
              </dd>
            </div>
            <div>
              <dt className="text-text-muted">Turno</dt>
              <dd>{shiftLabel(group.shift)}</dd>
            </div>
            <div>
              <dt className="text-text-muted">Vagas</dt>
              <dd>{group.capacity}</dd>
            </div>
            <div>
              <dt className="text-text-muted">Turmas-disciplina</dt>
              <dd>{group.sections.length}</dd>
            </div>
          </dl>
        </CardContent>
      </Card>
      <section className="mt-6 grid gap-3" aria-labelledby="sections-title">
        <h2 id="sections-title" className="text-lg font-semibold">
          Disciplinas e professores
        </h2>
        <SectionsTable
          sections={group.sections}
          caption={`Turmas-disciplina de ${group.name}`}
          options={options}
          unitId={group.unit_id}
        />
      </section>
    </>
  );
}
