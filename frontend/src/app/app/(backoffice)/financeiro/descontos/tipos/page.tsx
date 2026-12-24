import type { Metadata } from "next";

import { DiscountTypes } from "@/components/finance/discount-types";
import { PageHeader } from "@/components/layout/page-header";
import { DISCOUNTS, FINANCE, type DiscountType } from "@/lib/finance";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Tipos de desconto" };

/** Cadastro dos tipos de bolsa e desconto (T-154). */
export default async function DiscountTypesPage() {
  const access = await getTenantAccess();
  requireModule(access, "finance");
  requirePermission(access, "finance.plan.manage");
  return (
    <>
      <PageHeader
        title="Tipos de desconto"
        breadcrumbs={[
          { label: "Financeiro", href: FINANCE },
          { label: "Descontos", href: DISCOUNTS },
          { label: "Tipos" },
        ]}
      />
      <DiscountTypes items={await loadOrRedirect<DiscountType[]>("finance/discount-types/")} />
    </>
  );
}
