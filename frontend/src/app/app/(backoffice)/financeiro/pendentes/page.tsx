import { CheckCircle2 } from "lucide-react";
import type { Metadata } from "next";

import { PendingEnrollments } from "@/components/finance/pending-enrollments";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import { FINANCE, type PendingList } from "@/lib/finance";
import { todayIso } from "@/lib/format";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Matrículas sem parcelas" };

/** Matrículas ativas que ainda não geraram cobrança (RN-FIN-002). */
export default async function PendingPage() {
  const access = await getTenantAccess();
  requireModule(access, "finance");
  requirePermission(access, "finance.installment.view");
  const data = await loadOrRedirect<PendingList>("finance/pending/");
  return (
    <>
      <PageHeader
        title="Matrículas sem parcelas"
        description="Matrículas ativas que ainda não têm cobrança: a série não tinha plano quando foram efetivadas."
        breadcrumbs={[{ label: "Financeiro", href: FINANCE }, { label: "Matrículas sem parcelas" }]}
      />
      {/* Fica montado com a lista vazia para o aviso da última geração não sumir. */}
      <PendingEnrollments data={data} month={todayIso().slice(0, 7)} />
      {data.total === 0 ? (
        <EmptyState
          className="mt-4"
          icon={CheckCircle2}
          title="Nenhuma matrícula sem parcelas"
          description="Toda matrícula ativa dos períodos não encerrados tem cobrança."
        />
      ) : null}
    </>
  );
}
