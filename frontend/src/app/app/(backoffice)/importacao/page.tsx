import { FileUp } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { ImportUploadForm, TemplateLinks } from "@/components/imports/imports";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { formatDateTime } from "@/lib/format";
import { jobStatus } from "@/lib/imports";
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
          <Table caption="Lotes de importação">
            <THead>
              <tr>
                <Th>Arquivo</Th>
                <Th>Origem</Th>
                <Th>Enviado em</Th>
                <Th>Linhas</Th>
                <Th>Situação</Th>
              </tr>
            </THead>
            <TBody>
              {jobs.map((job) => {
                const label = jobStatus(job.status);
                return (
                  <tr key={job.id}>
                    <Td>
                      <Link
                        href={`/app/importacao/${job.id}`}
                        className="text-primary font-medium underline-offset-4 hover:underline"
                      >
                        {job.file_name}
                      </Link>
                    </Td>
                    <Td>{job.source_system}</Td>
                    <Td>{formatDateTime(job.created_at)}</Td>
                    <Td>
                      {job.total_rows}
                      <span className="text-text-muted block text-xs">
                        {job.status === "completed"
                          ? `${job.imported_rows} importada(s), ${job.failed_rows} falha(s)`
                          : `${job.valid_rows + job.warning_rows} prontas, ${job.invalid_rows} rejeitada(s)`}
                      </span>
                    </Td>
                    <Td>
                      <StatusBadge tone={label.tone}>{label.label}</StatusBadge>
                    </Td>
                  </tr>
                );
              })}
            </TBody>
          </Table>
        )}
      </div>
    </>
  );
}
