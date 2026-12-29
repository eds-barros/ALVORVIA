import type { Metadata } from "next";

import { PageHeader } from "@/components/layout/page-header";
import { StockItems } from "@/components/supplies/registers";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";
import { MANAGE_STOCK, SUPPLIES, VIEW_STOCK, type StockItem } from "@/lib/supplies";

export const metadata: Metadata = { title: "Itens do almoxarifado" };

/** Catálogo de itens de consumo (RF-SUP-001). */
export default async function StockItemsPage() {
  const access = await getTenantAccess();
  requireModule(access, "supplies");
  requirePermission(access, VIEW_STOCK);
  return (
    <>
      <PageHeader
        title="Itens"
        breadcrumbs={[{ label: "Estoque", href: SUPPLIES }, { label: "Itens" }]}
      />
      <StockItems
        items={await loadOrRedirect<StockItem[]>("supplies/items/")}
        canManage={access.permissions.includes(MANAGE_STOCK)}
      />
    </>
  );
}
