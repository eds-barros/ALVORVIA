import type { Metadata } from "next";
import { notFound } from "next/navigation";

import {
  CurriculumActions,
  CurriculumEditor,
  CurriculumHeaderDialog,
} from "@/components/curriculum/curriculum-editor";
import { PageHeader } from "@/components/layout/page-header";
import { InlineAlert } from "@/components/ui/inline-alert";
import { StatusBadge } from "@/components/ui/status-badge";
import type { components } from "@/lib/api/schema";
import { curriculumStatus, formatHours } from "@/lib/curriculum";
import { formatDate } from "@/lib/format";
import { isUuid } from "@/lib/server/params";
import { getTenantAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Matriz curricular" };

type Detail = components["schemas"]["CurriculumDetail"];
type Program = components["schemas"]["Program"];
type Subject = components["schemas"]["Subject"];

/** Matriz curricular versionada: níveis, disciplinas, requisitos e ciclo de vida (ADR-0014). */
export default async function CurriculumPage({ params }: { params: Promise<{ id: string }> }) {
  const [{ id }, access] = await Promise.all([params, getTenantAccess()]);
  requirePermission(access, "curriculum.structure.view");
  if (!isUuid(id)) notFound();
  const canManage = access.permissions.includes("curriculum.structure.manage");
  const curriculum = await loadOrRedirect<Detail>(`curriculum/curricula/${id}/`);
  const draft = curriculum.status === "draft";
  const [program, subjects] = await Promise.all([
    loadOrRedirect<Program>(`curriculum/programs/${curriculum.program.id}/`),
    canManage && draft
      ? loadOrRedirect<Subject[]>("curriculum/subjects/")
      : Promise.resolve([] as Subject[]),
  ]);
  const status = curriculumStatus(curriculum.status);
  const higher = program.education_level === "higher";
  const credits =
    higher && (curriculum.min_credits_per_period ?? curriculum.max_credits_per_period) != null
      ? ` · ${curriculum.min_credits_per_period ?? "—"} a ${curriculum.max_credits_per_period ?? "—"} créditos por período`
      : "";

  return (
    <>
      <PageHeader
        title={`${curriculum.code} · versão ${curriculum.version}`}
        description={`${program.name} · vigência a partir de ${curriculum.valid_from_year} · hora-aula de ${curriculum.lesson_duration_minutes} min${credits}`}
        breadcrumbs={[
          { label: "Cursos e matrizes", href: "/app/cursos" },
          { label: program.name, href: `/app/cursos/${program.id}` },
          { label: `Versão ${curriculum.version}` },
        ]}
        actions={
          canManage ? (
            <div className="flex flex-wrap gap-2">
              {draft ? (
                <CurriculumHeaderDialog curriculum={curriculum} level={program.education_level} />
              ) : null}
              <CurriculumActions curriculum={curriculum} />
            </div>
          ) : undefined
        }
      />
      <div className="mb-4 flex flex-wrap items-center gap-3 text-sm">
        <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
        {curriculum.total_hours ? (
          <span>Carga horária obrigatória: {formatHours(curriculum.total_hours)}</span>
        ) : null}
        {curriculum.activated_at ? (
          <span className="text-text-muted">Ativada em {formatDate(curriculum.activated_at)}</span>
        ) : null}
      </div>
      {draft && curriculum.activation_issues.length > 0 ? (
        <div className="mb-4">
          <InlineAlert tone="warning" title="Pendências para ativar">
            <ul className="list-disc pl-5">
              {curriculum.activation_issues.map((issue) => (
                <li key={issue}>{issue}</li>
              ))}
            </ul>
          </InlineAlert>
        </div>
      ) : null}
      {!draft ? (
        <div className="mb-4">
          <InlineAlert tone="info" title="Matriz bloqueada para alteração">
            Alunos permanecem na versão em que ingressaram. Para mudar a matriz, crie uma nova
            versão.
          </InlineAlert>
        </div>
      ) : null}
      <CurriculumEditor
        curriculum={curriculum}
        level={program.education_level}
        canManage={canManage}
        subjects={subjects}
      />
    </>
  );
}
