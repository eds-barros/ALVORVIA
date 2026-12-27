import type { Metadata } from "next";

import { ExpenseCategories } from "@/components/finance/payable-registers";
import { PageHeader } from "@/components/layout/page-header";
import { PAYABLES, type ExpenseCategory } from "@/lib/payables";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Categorias de despesa" };

/** Cadastro das categorias de despesa (RF-FIN-010). */
export default async function ExpenseCategoriesPage() {
  const access = await getTenantAccess();
  requireModule(access, "finance");
  requirePermission(access, "finance.payable.view");
  return (
    <>
      <PageHeader
        title="Categorias de despesa"
        breadcrumbs={[
          { label: "Contas a pagar", href: PAYABLES },
          { label: "Categorias de despesa" },
        ]}
      />
      <ExpenseCategories
        items={await loadOrRedirect<ExpenseCategory[]>("finance/expense-categories/")}
        canManage={access.permissions.includes("finance.payable.manage")}
      />
    </>
  );
}
