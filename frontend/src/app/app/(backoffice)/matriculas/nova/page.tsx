import type { Metadata } from "next";

import { EnrollmentForm, type PeriodChoice } from "@/components/enrollment/enrollment-form";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent } from "@/components/ui/card";
import type { components } from "@/lib/api/schema";
import { param, type SearchParams } from "@/lib/server/params";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Nova matrícula" };

type UnitOption = components["schemas"]["UnitOption"];
type Period = components["schemas"]["Period"];

/** Registrar matrícula (HU-MAT-002): a vaga fica reservada até a efetivação. */
export default async function NewEnrollmentPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requireModule(access, "enrollment");
  requirePermission(access, "enrollment.enrollment.manage");
  const [units, periods] = await Promise.all([
    loadOrRedirect<UnitOption[]>("institution/units/options/"),
    loadOrRedirect<Period[]>("institution/periods/?education_level=basic"),
  ]);
  const open: PeriodChoice[] = periods
    .filter((p) => p.status !== "closed")
    .map((p) => ({ id: p.id, name: p.name, unit_id: p.unit_id }));
  const withPeriods = units.filter((u) => open.some((p) => p.unit_id === u.id));

  return (
    <>
      <PageHeader
        title="Nova matrícula"
        description="Escolha o aluno, a turma e o responsável financeiro."
      />
      <Card>
        <CardContent className="pt-6">
          <EnrollmentForm
            units={withPeriods}
            periods={open}
            initialQuery={param(params, "q", 100)}
            canOverride={access.permissions.includes("enrollment.capacity.override")}
          />
        </CardContent>
      </Card>
    </>
  );
}
