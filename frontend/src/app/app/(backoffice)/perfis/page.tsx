import { Plus } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { getTenantAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Perfis" };

type Role = components["schemas"]["Role"];

/** Perfis padrão (definidos pelo sistema) e personalizados da instituição (HU-IAM-006). */
export default async function RolesPage() {
  const access = await getTenantAccess();
  requirePermission(access, "access.role.view");
  const canManage = access.permissions.includes("access.role.manage");
  const roles = await loadOrRedirect<Role[]>("access/roles/");

  return (
    <>
      <PageHeader
        title="Perfis"
        description="Os perfis padrão são mantidos pelo ALVORVIA. Para ajustar permissões, crie um perfil personalizado."
        actions={
          canManage ? (
            <Button asChild>
              <Link href="/app/perfis/novo">
                <Plus aria-hidden="true" />
                Novo perfil
              </Link>
            </Button>
          ) : undefined
        }
      />
      <Table caption="Perfis da instituição">
        <THead>
          <tr>
            <Th>Perfil</Th>
            <Th>Tipo</Th>
            <Th>Permissões</Th>
            <Th>Verificação em duas etapas</Th>
          </tr>
        </THead>
        <TBody>
          {roles.map((role) => (
            <tr key={role.id}>
              <Td>
                <a
                  href={`/app/perfis/${role.id}`}
                  className="text-link font-medium underline-offset-2 hover:underline"
                >
                  {role.name}
                </a>
                {role.description ? (
                  <span className="text-text-muted block text-xs">{role.description}</span>
                ) : null}
              </Td>
              <Td>
                <StatusBadge tone={role.is_system ? "neutral" : "info"}>
                  {role.is_system ? "Padrão" : "Personalizado"}
                </StatusBadge>
              </Td>
              <Td>{role.permissions.length}</Td>
              <Td>{role.requires_mfa ? "Obrigatória" : "Opcional"}</Td>
            </tr>
          ))}
        </TBody>
      </Table>
    </>
  );
}
