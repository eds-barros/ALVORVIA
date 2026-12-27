import { FileUp } from "lucide-react";
import type { Metadata } from "next";

import { ImportUploadForm, TemplateLinks } from "@/components/imports/imports";
import { ImportJobTable } from "@/components/imports/job-table";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import type { components } from "@/lib/api/schema";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Importar matrículas" };

type ImportJob = components["schemas"]["ImportJob"];

/** Matrículas do ano em curso, trazidas de outro sistema (RF-IMP-006). */
export default async function CurrentEnrollmentsPage() {
  const access = await getTenantAccess();
  requireModule(access, "imports");
  requirePermission(access, "imports.enrollment.manage");
  requireModule(access, "enrollment");
  const jobs = await loadOrRedirect<ImportJob[]>("imports/jobs/?kind=current_enrollments");

  return (
    <>
      <PageHeader
        title="Importar matrículas"
        description="Alunos que já estudam na escola, colocados nas turmas do ano em curso."
        breadcrumbs={[
          access.permissions.includes("imports.job.manage")
            ? { label: "Importação", href: "/app/importacao" }
            : { label: "Importação" },
          { label: "Importar matrículas" },
        ]}
        actions={<TemplateLinks kind="current_enrollments" />}
      />
      <div className="flex flex-col gap-6">
        <Card>
          <CardHeader>
            <CardTitle>Nova importação</CardTitle>
            <CardDescription>
              Importe os alunos e crie as turmas antes. As matrículas entram ativas, sem documentos,
              contrato nem parcelas: isso já foi resolvido no outro sistema. O que falta pagar entra
              por Importar saldos.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ImportUploadForm kind="current_enrollments" />
          </CardContent>
        </Card>
        {jobs.length === 0 ? (
          <EmptyState
            icon={FileUp}
            title="Nenhuma matrícula importada"
            description="Os lotes enviados aparecem aqui."
          />
        ) : (
          <ImportJobTable jobs={jobs} />
        )}
      </div>
    </>
  );
}
