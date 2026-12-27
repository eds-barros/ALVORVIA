import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { PageHeader } from "@/components/layout/page-header";
import { ReportList } from "@/components/reports/report-list";
import type { components } from "@/lib/api/schema";
import { todayIso } from "@/lib/format";
import { canExport, type ReportPeriod } from "@/lib/reports";
import { getTenantAccess, loadOrRedirect } from "@/lib/server/session";

export const metadata: Metadata = { title: "Relatórios" };

/** Relatórios operacionais em Excel e PDF (RF-BI-002, T-195). */
export default async function ReportsPage() {
  const access = await getTenantAccess();
  const students = canExport(access, "students");
  const classes = canExport(access, "classes");
  const delinquency = canExport(access, "delinquency");
  const installments = canExport(access, "installments");
  const payables = canExport(access, "payables");
  if (!students && !classes && !delinquency && !installments && !payables)
    redirect("/sem-permissao");
  const [studentPeriods, classPeriods, finance] = await Promise.all([
    students ? loadOrRedirect<ReportPeriod[]>("enrollment/reports/options/") : undefined,
    classes ? loadOrRedirect<ReportPeriod[]>("academic/reports/options/") : undefined,
    delinquency || installments || payables
      ? loadOrRedirect<components["schemas"]["FinanceReportOptions"]>("finance/reports/options/")
      : undefined,
  ]);
  return (
    <>
      <PageHeader
        title="Relatórios"
        description="Exporte em Excel ou PDF. Os arquivos têm dados pessoais, e cada exportação fica registrada na auditoria."
      />
      <ReportList
        studentPeriods={studentPeriods}
        classPeriods={classPeriods}
        financeUnits={finance?.units}
        delinquency={delinquency}
        installments={installments}
        payables={payables}
        today={todayIso()}
      />
    </>
  );
}
