import { CircleCheck } from "lucide-react";
import type { Metadata } from "next";

import { ChargeAttentionList } from "@/components/finance/charge-actions";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { FINANCE, type ChargeAttention } from "@/lib/finance";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Cobranças a resolver" };

/** Pagamentos que não tiveram baixa automática e cobranças que falharam (HU-FIN-003). */
export default async function ChargesPage() {
  const access = await getTenantAccess();
  requireModule(access, "finance");
  requirePermission(access, "finance.payment.manage");
  const items = await loadOrRedirect<ChargeAttention[]>("finance/charges/attention/");
  return (
    <>
      <PageHeader
        title="Cobranças a resolver"
        description="Pagamentos que o sistema não pôde baixar sozinho e boletos que não foram emitidos."
        breadcrumbs={[{ label: "Financeiro", href: FINANCE }, { label: "Cobranças a resolver" }]}
      />
      {items.length === 0 ? (
        <EmptyState
          icon={CircleCheck}
          title="Nada a resolver"
          description="Os pagamentos do gateway com o valor certo recebem baixa sozinhos."
        />
      ) : (
        <Card>
          <CardContent>
            <ChargeAttentionList items={items} />
          </CardContent>
        </Card>
      )}
    </>
  );
}
