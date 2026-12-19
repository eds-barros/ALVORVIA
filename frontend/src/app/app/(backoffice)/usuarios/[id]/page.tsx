import type { Metadata } from "next";
import { notFound } from "next/navigation";

import {
  AssignRoleForm,
  MemberStatusActions,
  RemoveAssignmentButton,
} from "@/components/access/member-actions";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { formatDate, formatDateTime } from "@/lib/format";
import { membershipStatus } from "@/lib/labels";
import { isUuid } from "@/lib/server/params";
import { getTenantAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Usuário" };

type Member = components["schemas"]["Member"];
type Role = components["schemas"]["Role"];

export default async function UserDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const [access, { id }] = await Promise.all([getTenantAccess(), params]);
  requirePermission(access, "access.user.view");
  if (!isUuid(id)) notFound();
  const canManage = access.permissions.includes("access.user.manage");
  const isSelf = id === access.user_id;
  const [member, roles] = await Promise.all([
    loadOrRedirect<Member>(`access/users/${id}/`),
    canManage ? loadOrRedirect<Role[]>("access/roles/") : Promise.resolve([] as Role[]),
  ]);
  const label = membershipStatus(member.status);
  const editable = canManage && !isSelf && member.status !== "revoked";

  return (
    <>
      <PageHeader
        title={member.display_name || member.email}
        breadcrumbs={[{ label: "Usuários", href: "/app/usuarios" }, { label: member.email }]}
        actions={<StatusBadge tone={label.tone}>{label.label}</StatusBadge>}
      />
      <div className="flex flex-col gap-6">
        <Card>
          <CardHeader>
            <CardTitle>Dados de acesso</CardTitle>
          </CardHeader>
          <CardContent>
            <dl className="grid gap-3 text-sm sm:grid-cols-2">
              <div>
                <dt className="text-text-muted">E-mail</dt>
                <dd>{member.email}</dd>
              </div>
              <div>
                <dt className="text-text-muted">Verificação em duas etapas</dt>
                <dd>{member.has_mfa ? "Ativa" : "Inativa"}</dd>
              </div>
              <div>
                <dt className="text-text-muted">Convidado em</dt>
                <dd>{formatDateTime(member.invited_at)}</dd>
              </div>
              <div>
                <dt className="text-text-muted">Último acesso</dt>
                <dd>{formatDateTime(member.last_access_at)}</dd>
              </div>
            </dl>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Perfis</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            {isSelf && canManage ? (
              <p className="text-text-muted text-sm">
                Você não pode alterar os próprios perfis. Peça a outro administrador.
              </p>
            ) : null}
            {member.roles.length === 0 ? (
              <p className="text-text-muted text-sm">Nenhum perfil atribuído.</p>
            ) : (
              <Table caption="Perfis atribuídos">
                <THead>
                  <tr>
                    <Th>Perfil</Th>
                    <Th>Unidade</Th>
                    <Th>Válido até</Th>
                    {editable ? <Th className="w-12">Ações</Th> : null}
                  </tr>
                </THead>
                <TBody>
                  {member.roles.map((assignment) => (
                    <tr key={assignment.id}>
                      <Td>{assignment.role_name}</Td>
                      <Td>{assignment.unit_id ? "Unidade específica" : "Todas as unidades"}</Td>
                      <Td>{formatDate(assignment.valid_until)}</Td>
                      {editable ? (
                        <Td>
                          <RemoveAssignmentButton
                            userId={member.user_id}
                            assignmentId={assignment.id}
                            roleName={assignment.role_name}
                          />
                        </Td>
                      ) : null}
                    </tr>
                  ))}
                </TBody>
              </Table>
            )}
            {editable ? <AssignRoleForm userId={member.user_id} roles={roles} /> : null}
          </CardContent>
        </Card>

        {canManage && !isSelf ? (
          <Card>
            <CardHeader>
              <CardTitle>Situação do acesso</CardTitle>
            </CardHeader>
            <CardContent>
              <MemberStatusActions userId={member.user_id} status={member.status} />
            </CardContent>
          </Card>
        ) : null}
      </div>
    </>
  );
}
