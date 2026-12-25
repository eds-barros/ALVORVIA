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

export const metadata: Metadata = { title: "Importação" };

type ImportJob = components["schemas"]["ImportJob"];

/** T-180: envio da planilha de alunos e responsáveis e histórico de lotes (HU-IMP-001). */
export default async function ImportsPage() {
  const access = await getTenantAccess();
  requireModule(access, "imports");
  requirePermission(access, "imports.job.manage");
  const jobs = await loadOrRedirect<ImportJob[]>("imports/jobs/");

  return (
    <>
      <PageHeader
        title="Importação"
        description="Alunos e responsáveis de sistemas legados, com validação antes de gravar."
        actions={<TemplateLinks />}
      />
      <div className="flex flex-col gap-6">
        <Card>
          <CardHeader>
            <CardTitle>Nova importação</CardTitle>
            <CardDescription>
              Baixe o modelo, preencha uma linha por aluno (até dois responsáveis) e envie. Você
              confere o relatório antes de confirmar.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ImportUploadForm />
          </CardContent>
        </Card>
        {jobs.length === 0 ? (
          <EmptyState
            icon={FileUp}
            title="Nenhuma importação enviada"
            description="Os lotes enviados aparecem aqui."
          />
        ) : (
          <ImportJobTable jobs={jobs} />
        )}
      </div>
    </>
  );
}
