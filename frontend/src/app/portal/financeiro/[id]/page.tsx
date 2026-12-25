import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { PortalInstallmentPanel } from "@/components/finance/portal-finance";
import { PageHeader } from "@/components/layout/page-header";
import {
  formatMonth,
  installmentTitle,
  PORTAL_FINANCE,
  type PortalInstallmentDetail,
} from "@/lib/finance";
import { isUuid } from "@/lib/server/params";
import { getTenantAccess, loadOrRedirect, requireModule } from "@/lib/server/session";

export const metadata: Metadata = { title: "Parcela" };

/** PIX e boleto de uma parcela (T-411). */
export default async function PortalInstallmentPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const [access, { id }] = await Promise.all([getTenantAccess(), params]);
  requireModule(access, "finance");
  if (!isUuid(id)) notFound();
  const item = await loadOrRedirect<PortalInstallmentDetail>(`finance/portal/installments/${id}/`);
  return (
    <>
      <PageHeader
        title={installmentTitle(item)}
        description={
          item.description
            ? "Saldo anterior"
            : [formatMonth(item.competence), item.period_name].filter(Boolean).join(" · ")
        }
        breadcrumbs={[{ label: "Financeiro", href: PORTAL_FINANCE }, { label: "Parcela" }]}
      />
      <PortalInstallmentPanel item={item} />
    </>
  );
}
