import type { Metadata } from "next";

import { TenantCreateForm } from "@/components/console/tenant-create-form";
import { PageHeader } from "@/components/layout/page-header";
import { InlineAlert } from "@/components/ui/inline-alert";
import type { components } from "@/lib/api/schema";
import { getServerConfig } from "@/lib/config";
import { getPlatformAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Provisionar instituição" };

type Plan = components["schemas"]["Plan"];

export default async function NewTenantPage() {
  const access = await getPlatformAccess();
  requirePermission(access, "platform.tenant.manage");
  const plans = (await loadOrRedirect<Plan[]>("platform/plans/")).filter(
    (p) => p.is_active !== false,
  );
  return (
    <>
      <PageHeader
        title="Provisionar instituição"
        breadcrumbs={[{ label: "Instituições", href: "/console/instituicoes" }, { label: "Nova" }]}
      />
      {plans.length === 0 ? (
        <InlineAlert tone="warning" title="Nenhum plano ativo">
          Cadastre um plano antes de provisionar uma instituição.
        </InlineAlert>
      ) : (
        <TenantCreateForm plans={plans} baseDomain={getServerConfig().ALVORVIA_BASE_DOMAIN} />
      )}
    </>
  );
}
