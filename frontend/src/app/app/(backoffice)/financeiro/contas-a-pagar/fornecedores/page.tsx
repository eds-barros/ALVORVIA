import type { Metadata } from "next";

import { Suppliers } from "@/components/finance/payable-registers";
import { PageHeader } from "@/components/layout/page-header";
import { PAYABLES, type Supplier } from "@/lib/payables";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Fornecedores" };

/** Cadastro de fornecedores e prestadores (RF-FIN-010). */
export default async function SuppliersPage() {
  const access = await getTenantAccess();
  requireModule(access, "finance");
  requirePermission(access, "finance.payable.view");
  return (
    <>
      <PageHeader
        title="Fornecedores"
        breadcrumbs={[{ label: "Contas a pagar", href: PAYABLES }, { label: "Fornecedores" }]}
      />
      <Suppliers
        items={await loadOrRedirect<Supplier[]>("finance/suppliers/")}
        canManage={access.permissions.includes("finance.payable.manage")}
      />
    </>
  );
}
