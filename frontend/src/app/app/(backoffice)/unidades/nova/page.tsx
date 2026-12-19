import type { Metadata } from "next";

import { UnitForm } from "@/components/institution/unit-form";
import { PageHeader } from "@/components/layout/page-header";
import type { components } from "@/lib/api/schema";
import { getTenantAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Nova unidade" };

type Unit = components["schemas"]["Unit"];

export default async function NewUnitPage() {
  const access = await getTenantAccess();
  requirePermission(access, "institution.unit.manage");
  const units = await loadOrRedirect<Unit[]>("institution/units/");
  return (
    <>
      <PageHeader
        title="Nova unidade"
        breadcrumbs={[{ label: "Unidades", href: "/app/unidades" }, { label: "Nova unidade" }]}
      />
      <UnitForm parents={units.map((u) => ({ id: u.id, name: u.name }))} />
    </>
  );
}
