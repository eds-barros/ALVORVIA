import { Wallet } from "lucide-react";
import type { Metadata } from "next";
import { cookies } from "next/headers";

import { PortalInstallments } from "@/components/finance/portal-finance";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import type { PortalInstallment } from "@/lib/finance";
import { selectedStudent, STUDENT_COOKIE, type PortalContext } from "@/lib/portal";
import { getTenantAccess, loadOrRedirect, requireModule } from "@/lib/server/session";

export const metadata: Metadata = { title: "Financeiro" };

/** Parcelas do aluno selecionado, só para quem paga (T-410, HU-POR-002). */
export default async function PortalFinancePage() {
  const [access, context, jar] = await Promise.all([
    getTenantAccess(),
    loadOrRedirect<PortalContext>("portal/context/"),
    cookies(),
  ]);
  requireModule(access, "finance");
  const student = selectedStudent(context.students, jar.get(STUDENT_COOKIE)?.value);
  const items = student?.is_payer
    ? await loadOrRedirect<PortalInstallment[]>(
        `finance/portal/students/${student.id}/installments/`,
      )
    : [];
  return (
    <>
      <PageHeader title="Financeiro" {...(student ? { description: student.name } : {})} />
      {items.length === 0 ? (
        <EmptyState
          icon={Wallet}
          title="Nenhuma parcela em seu nome"
          description="As parcelas aparecem para o responsável financeiro da matrícula."
        />
      ) : (
        <PortalInstallments items={items} />
      )}
    </>
  );
}
