import type { Meta, StoryObj } from "@storybook/react-vite";

import { AuditTrail } from "@/components/audit/audit-trail";
import { TenantModules } from "@/components/console/tenant-modules";

import { InviteUserDialog } from "./invite-user-dialog";
import { AssignRoleForm, MemberStatusActions } from "./member-actions";
import { RoleForm } from "./role-form";
import { GrantSupportForm } from "./support-grants";

const meta = {
  title: "Administração/Telas",
  component: RoleForm,
  args: {
    catalog: [
      {
        code: "access.user.view",
        module: "access",
        description: "Consultar usuários e perfis atribuídos",
      },
      {
        code: "access.user.manage",
        module: "access",
        description: "Convidar, desativar usuários e atribuir perfis",
      },
      {
        code: "audit.entry.view",
        module: "audit",
        description: "Consultar a trilha de auditoria",
        is_sensitive: true,
      },
    ],
  },
} satisfies Meta<typeof RoleForm>;

export default meta;
type Story = StoryObj<typeof meta>;

export const NovoPerfil: Story = {};
export const PerfilPadrao: Story = {
  args: {
    readOnly: true,
    initial: {
      id: "r1",
      code: "secretary",
      name: "Secretaria",
      description: "Cadastros, matrícula, documentos e histórico.",
      requires_mfa: true,
      permissions: ["access.user.view"],
    },
  },
};

export const Usuario: Story = {
  render: () => (
    <div className="flex flex-col gap-6">
      <InviteUserDialog roles={[{ code: "secretary", name: "Secretaria" }]} />
      <AssignRoleForm userId="u1" roles={[{ code: "teacher", name: "Professor" }]} />
      <MemberStatusActions userId="u1" status="active" />
    </div>
  ),
};

export const AcessoDoSuporte: Story = {
  render: () => <GrantSupportForm maxHours={72} />,
};

export const Auditoria: Story = {
  render: () => (
    <AuditTrail
      basePath="/app/auditoria"
      exportHref="/api/bff/audit/entries/export"
      filters={{ from: "", to: "", action: "", outcome: "", entity_type: "", actor_id: "" }}
      page={{
        next: "http://api/audit/entries/?cursor=c2",
        previous: null,
        results: [
          {
            id: "e1",
            occurred_at: "2026-12-18T15:30:00Z",
            actor_id: "0b9a2f00-0000-4000-8000-000000000001",
            actor_type: "user",
            active_role: "admin",
            action: "permission_change",
            outcome: "success",
            entity_type: "identity.User",
            changes: { roles: ["teacher"] },
            ip_address: "200.1.1.1",
            request_id: "a1b2c3",
          },
          {
            id: "e2",
            occurred_at: "2026-12-18T15:10:00Z",
            actor_id: null,
            actor_type: "anonymous",
            action: "login_failed",
            outcome: "failure",
            reason: "invalid_password",
          },
        ],
      }}
    />
  ),
};

export const ModulosDaInstituicao: Story = {
  render: () => (
    <TenantModules
      tenantId="t1"
      canManage
      rows={[
        {
          code: "core",
          name: "Núcleo",
          is_core: true,
          inPlan: true,
          effective: true,
          override: null,
          reason: "",
        },
        {
          code: "finance",
          name: "Financeiro",
          is_core: false,
          inPlan: true,
          effective: true,
          override: null,
          reason: "",
        },
        {
          code: "portal",
          name: "Portal",
          is_core: false,
          inPlan: false,
          effective: false,
          override: false,
          reason: "",
        },
      ]}
    />
  ),
};
