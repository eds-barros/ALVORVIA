import type { Metadata } from "next";

import { PageHeader } from "@/components/layout/page-header";
import { StockLocations } from "@/components/supplies/registers";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";
import { MANAGE_STOCK, SUPPLIES, VIEW_STOCK, type StockLocation } from "@/lib/supplies";

export const metadata: Metadata = { title: "Locais de estoque" };

/** Locais de guarda das unidades do perfil (RF-SUP-001). */
export default async function StockLocationsPage() {
  const access = await getTenantAccess();
  requireModule(access, "supplies");
  requirePermission(access, VIEW_STOCK);
  const [items, units] = await Promise.all([
    loadOrRedirect<StockLocation[]>("supplies/locations/"),
    loadOrRedirect<{ id: string; name: string }[]>("institution/units/options/"),
  ]);
  return (
    <>
      <PageHeader
        title="Locais"
        breadcrumbs={[{ label: "Estoque", href: SUPPLIES }, { label: "Locais" }]}
      />
      <StockLocations
        items={items}
        units={units}
        canManage={access.permissions.includes(MANAGE_STOCK)}
      />
    </>
  );
}
