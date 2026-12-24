import type { Metadata } from "next";
import { headers } from "next/headers";

import { GatewayForm } from "@/components/finance/gateway-form";
import { PageHeader } from "@/components/layout/page-header";
import { FINANCE, type Gateway } from "@/lib/finance";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Gateway de pagamento" };

/** Conta do gateway em nome da escola (RN-FIN-010). */
export default async function GatewayPage() {
  const [access, head] = await Promise.all([getTenantAccess(), headers()]);
  requireModule(access, "finance");
  requirePermission(access, "finance.gateway.manage");
  const gateway = await loadOrRedirect<Gateway>("finance/gateway/");
  return (
    <>
      <PageHeader
        title="Gateway de pagamento"
        description="Emite boleto e PIX na conta da escola. O ALVORVIA não movimenta dinheiro."
        breadcrumbs={[{ label: "Financeiro", href: FINANCE }, { label: "Gateway" }]}
      />
      <GatewayForm gateway={gateway} origin={`https://${head.get("host") ?? ""}`} />
    </>
  );
}
