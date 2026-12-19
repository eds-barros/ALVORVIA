import type { Metadata } from "next";

import { RoleForm } from "@/components/access/role-form";
import { PageHeader } from "@/components/layout/page-header";
import type { components } from "@/lib/api/schema";
import { getTenantAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Novo perfil" };

type Permission = components["schemas"]["Permission"];

export default async function NewRolePage() {
  const access = await getTenantAccess();
  requirePermission(access, "access.role.manage");
  const catalog = await loadOrRedirect<Permission[]>("access/permissions/");
  // Só aparecem as permissões que o próprio administrador tem (RN-IAM-007).
  const grantable = catalog.filter((p) => access.permissions.includes(p.code));
  return (
    <>
      <PageHeader
        title="Novo perfil"
        breadcrumbs={[{ label: "Perfis", href: "/app/perfis" }, { label: "Novo perfil" }]}
      />
      <RoleForm catalog={grantable} />
    </>
  );
}
