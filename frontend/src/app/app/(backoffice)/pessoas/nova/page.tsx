import type { Metadata } from "next";

import { PageHeader } from "@/components/layout/page-header";
import { PersonForm } from "@/components/people/person-form";
import { getTenantAccess, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Nova pessoa" };

export default async function NewPersonPage() {
  const access = await getTenantAccess();
  requirePermission(access, "people.person.manage");
  return (
    <>
      <PageHeader
        title="Nova pessoa"
        description="Depois de salvar, atribua os papéis (aluno, professor, funcionário) e vincule responsáveis."
        breadcrumbs={[{ label: "Pessoas", href: "/app/pessoas" }, { label: "Nova pessoa" }]}
      />
      <PersonForm canEditIdentity />
    </>
  );
}
