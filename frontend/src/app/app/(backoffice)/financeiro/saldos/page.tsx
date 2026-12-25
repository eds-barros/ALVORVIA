import { FileUp } from "lucide-react";
import type { Metadata } from "next";

import { ImportUploadForm, TemplateLinks } from "@/components/imports/imports";
import { ImportJobTable } from "@/components/imports/job-table";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import type { components } from "@/lib/api/schema";
import { FINANCE } from "@/lib/finance";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Importar saldos" };

type ImportJob = components["schemas"]["ImportJob"];

/** Saldos em aberto de outro sistema (RF-IMP-003). */
export default async function BalancesPage() {
  const access = await getTenantAccess();
  requireModule(access, "imports");
  requirePermission(access, "imports.balance.manage");
  requireModule(access, "finance");
  const jobs = await loadOrRedirect<ImportJob[]>("imports/jobs/?kind=open_balances");

  return (
    <>
      <PageHeader
        title="Importar saldos"
        description="Dívidas em aberto trazidas do sistema anterior, com validação antes de gravar."
        breadcrumbs={[
          access.permissions.includes("finance.installment.view")
            ? { label: "Financeiro", href: FINANCE }
            : { label: "Financeiro" },
          { label: "Importar saldos" },
        ]}
        actions={<TemplateLinks kind="open_balances" />}
      />
      <div className="flex flex-col gap-6">
        <Card>
          <CardHeader>
            <CardTitle>Nova importação</CardTitle>
            <CardDescription>
              Importe os alunos antes. Baixe o modelo, preencha uma linha por título e envie. Os
              saldos entram pelo valor informado, sem multa nem juros novos.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ImportUploadForm kind="open_balances" />
          </CardContent>
        </Card>
        {jobs.length === 0 ? (
          <EmptyState
            icon={FileUp}
            title="Nenhum saldo importado"
            description="Os lotes enviados aparecem aqui."
          />
        ) : (
          <ImportJobTable jobs={jobs} />
        )}
      </div>
    </>
  );
}
