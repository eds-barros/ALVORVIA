import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { UnitForm } from "@/components/institution/unit-form";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent } from "@/components/ui/card";
import type { components } from "@/lib/api/schema";
import { unitKindLabel, unitLevels } from "@/lib/institution";
import { isUuid } from "@/lib/server/params";
import { getTenantAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Unidade" };

type Unit = components["schemas"]["Unit"];

export default async function UnitPage({ params }: { params: Promise<{ id: string }> }) {
  const [{ id }, access] = await Promise.all([params, getTenantAccess()]);
  requirePermission(access, "institution.unit.view");
  if (!isUuid(id)) notFound();
  const canManage = access.permissions.includes("institution.unit.manage");
  const [unit, units] = await Promise.all([
    loadOrRedirect<Unit>(`institution/units/${id}/`),
    loadOrRedirect<Unit[]>("institution/units/"),
  ]);

  return (
    <>
      <PageHeader
        title={unit.name}
        breadcrumbs={[{ label: "Unidades", href: "/app/unidades" }, { label: unit.name }]}
      />
      {canManage ? (
        <UnitForm initial={unit} parents={units.map((u) => ({ id: u.id, name: u.name }))} />
      ) : (
        <Card>
          <CardContent>
            <dl className="grid gap-3 text-sm sm:grid-cols-2">
              <div>
                <dt className="text-text-muted">Código</dt>
                <dd className="font-mono">{unit.code}</dd>
              </div>
              <div>
                <dt className="text-text-muted">Tipo</dt>
                <dd>{unitKindLabel(unit.kind)}</dd>
              </div>
              <div>
                <dt className="text-text-muted">Níveis</dt>
                <dd>{unitLevels(unit)}</dd>
              </div>
              <div>
                <dt className="text-text-muted">Município</dt>
                <dd>{unit.city_name ? `${unit.city_name}/${unit.state}` : "—"}</dd>
              </div>
            </dl>
          </CardContent>
        </Card>
      )}
    </>
  );
}
