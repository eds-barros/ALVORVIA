import type { Metadata } from "next";

import { PageHeader } from "@/components/layout/page-header";
import {
  PortalConsents,
  PortalRequestForm,
  PortalRequests,
} from "@/components/privacy/portal-privacy";
import { InlineAlert } from "@/components/ui/inline-alert";
import type { PortalPrivacy } from "@/lib/privacy";
import { getTenantAccess, loadOrRedirect, requireModule } from "@/lib/server/session";

export const metadata: Metadata = { title: "Privacidade" };

/** Direitos do titular no portal: autorizações e pedidos (T-430, HU-POR-004). */
export default async function PortalPrivacyPage() {
  requireModule(await getTenantAccess(), "portal");
  const data = await loadOrRedirect<PortalPrivacy>("privacy/portal/");

  return (
    <>
      <PageHeader
        title="Privacidade"
        description="Seus dados na escola: o que você autoriza e o que quer pedir."
        breadcrumbs={[{ label: "Mais", href: "/portal/mais" }, { label: "Privacidade" }]}
      />
      <div className="flex flex-col gap-4">
        <PortalConsents consents={data.consents} />
        {data.subjects.length > 0 ? (
          <PortalRequestForm data={data} />
        ) : (
          <InlineAlert tone="info" title="Peça ao seu responsável">
            Enquanto você é menor de idade, quem faz os pedidos é o seu responsável legal, no portal
            ou na secretaria.
          </InlineAlert>
        )}
        <PortalRequests requests={data.requests} />
      </div>
    </>
  );
}
