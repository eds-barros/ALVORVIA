import type { Metadata } from "next";

import {
  ContractTemplateForm,
  RequirementsSettings,
} from "@/components/enrollment/enrollment-settings";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { components } from "@/lib/api/schema";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Exigências e contrato" };

type S = components["schemas"];

/** Documentos exigidos e modelo de contrato da matrícula (RN-MAT-006, RF-MAT-006). */
export default async function EnrollmentSettingsPage() {
  const access = await getTenantAccess();
  requireModule(access, "enrollment");
  requirePermission(access, "enrollment.settings.manage");
  const [settings, template, programs] = await Promise.all([
    loadOrRedirect<S["RequirementSettings"]>("enrollment/document-requirements/"),
    loadOrRedirect<S["ContractTemplate"]>("enrollment/contract-template/"),
    access.permissions.includes("curriculum.structure.view")
      ? loadOrRedirect<S["Program"][]>("curriculum/programs/?education_level=basic")
      : Promise.resolve([]),
  ]);

  return (
    <>
      <PageHeader
        title="Exigências e contrato"
        description="O que a matrícula precisa ter para ser efetivada."
        breadcrumbs={[
          { label: "Matrículas", href: "/app/matriculas" },
          { label: "Exigências e contrato" },
        ]}
      />
      <div className="flex flex-col gap-4">
        <Card>
          <CardHeader>
            <CardTitle>Documentos exigidos</CardTitle>
          </CardHeader>
          <CardContent>
            <RequirementsSettings
              settings={settings}
              programs={programs.map((p) => ({ id: p.id, name: p.name }))}
            />
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Modelo de contrato</CardTitle>
          </CardHeader>
          <CardContent>
            <ContractTemplateForm template={template} />
          </CardContent>
        </Card>
      </div>
    </>
  );
}
