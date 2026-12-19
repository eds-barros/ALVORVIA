import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { RoleForm } from "@/components/access/role-form";
import { PageHeader } from "@/components/layout/page-header";
import { InlineAlert } from "@/components/ui/inline-alert";
import type { components } from "@/lib/api/schema";
import { isUuid } from "@/lib/server/params";
import { getTenantAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Perfil" };

type Permission = components["schemas"]["Permission"];
type Role = components["schemas"]["Role"];

export default async function RoleDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const [access, { id }] = await Promise.all([getTenantAccess(), params]);
  requirePermission(access, "access.role.view");
  if (!isUuid(id)) notFound();
  const [role, catalog] = await Promise.all([
    loadOrRedirect<Role>(`access/roles/${id}/`),
    loadOrRedirect<Permission[]>("access/permissions/"),
  ]);
  const readOnly = role.is_system || !access.permissions.includes("access.role.manage");
  // Na edição, mostra as permissões concedíveis e as que o perfil já tem.
  const visible = readOnly
    ? catalog.filter((p) => role.permissions.includes(p.code))
    : catalog.filter(
        (p) => access.permissions.includes(p.code) || role.permissions.includes(p.code),
      );

  return (
    <>
      <PageHeader
        title={role.name}
        breadcrumbs={[{ label: "Perfis", href: "/app/perfis" }, { label: role.name }]}
      />
      {role.is_system ? (
        <InlineAlert tone="info" title="Perfil padrão" className="mb-6">
          As permissões dos perfis padrão são definidas pelo ALVORVIA e atualizadas a cada versão.
        </InlineAlert>
      ) : null}
      <RoleForm
        catalog={visible}
        readOnly={readOnly}
        initial={{
          id: role.id,
          code: role.code,
          name: role.name,
          description: role.description ?? "",
          requires_mfa: role.requires_mfa ?? false,
          permissions: role.permissions,
        }}
      />
    </>
  );
}
