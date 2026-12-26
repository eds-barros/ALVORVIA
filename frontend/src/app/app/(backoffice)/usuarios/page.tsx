import { Users } from "lucide-react";
import type { Metadata } from "next";

import { InviteUserDialog } from "@/components/access/invite-user-dialog";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import { Field } from "@/components/ui/field";
import { FilterBar } from "@/components/ui/filter-bar";
import { Input } from "@/components/ui/input";
import { Pagination } from "@/components/ui/pagination";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { formatDateTime } from "@/lib/format";
import { MEMBERSHIP_STATUSES, membershipStatus } from "@/lib/labels";
import {
  param,
  type SearchParams,
  PAGE_SIZE,
  type Page,
  pageParam,
  pageQuery,
} from "@/lib/server/params";
import { getTenantAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Usuários" };

type Member = components["schemas"]["Member"];
type Role = components["schemas"]["Role"];

/** T-172: usuários da instituição, com perfis e situação (HU-IAM-005). */
export default async function UsersPage({ searchParams }: { searchParams: Promise<SearchParams> }) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requirePermission(access, "access.user.view");
  const canManage = access.permissions.includes("access.user.manage");
  const search = param(params, "search", 100);
  const status = param(params, "status", 20);
  const filters = { search, status };
  const page = pageParam(params);
  const [data, roles] = await Promise.all([
    loadOrRedirect<Page<Member>>(`access/users/${pageQuery(filters, page)}`),
    canManage ? loadOrRedirect<Role[]>("access/roles/") : Promise.resolve([] as Role[]),
  ]);

  return (
    <>
      <PageHeader
        title="Usuários"
        description="Pessoas com acesso à instituição e seus perfis."
        actions={canManage ? <InviteUserDialog roles={roles} /> : undefined}
      />
      <FilterBar clearHref="/app/usuarios">
        <Field id="search" label="Buscar por nome ou e-mail" optional className="sm:w-72">
          {(control) => <Input {...control} name="search" defaultValue={search} type="search" />}
        </Field>
        <Field id="status" label="Situação" optional className="sm:w-48">
          {(control) => (
            <Select {...control} name="status" defaultValue={status}>
              <option value="">Todas</option>
              {MEMBERSHIP_STATUSES.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </Select>
          )}
        </Field>
      </FilterBar>
      {data.count === 0 ? (
        <EmptyState
          icon={Users}
          title="Nenhum usuário encontrado"
          description={
            search || status ? "Ajuste os filtros e tente novamente." : "Convide a primeira pessoa."
          }
        />
      ) : (
        <>
          <Table caption="Usuários da instituição">
            <THead>
              <tr>
                <Th>Nome</Th>
                <Th>E-mail</Th>
                <Th>Perfis</Th>
                <Th>Situação</Th>
                <Th>Verificação em duas etapas</Th>
                <Th>Último acesso</Th>
              </tr>
            </THead>
            <TBody>
              {data.results.map((member) => {
                const label = membershipStatus(member.status);
                return (
                  <tr key={member.user_id}>
                    <Td>
                      <a
                        href={`/app/usuarios/${member.user_id}`}
                        className="text-link font-medium underline-offset-2 hover:underline"
                      >
                        {member.display_name || member.email}
                      </a>
                    </Td>
                    <Td>{member.email}</Td>
                    <Td>{member.roles.map((r) => r.role_name).join(", ") || "—"}</Td>
                    <Td>
                      <StatusBadge tone={label.tone}>{label.label}</StatusBadge>
                    </Td>
                    <Td>{member.has_mfa ? "Ativa" : "Inativa"}</Td>
                    <Td>{formatDateTime(member.last_access_at)}</Td>
                  </tr>
                );
              })}
            </TBody>
          </Table>
          <Pagination
            page={page}
            pageSize={PAGE_SIZE}
            total={data.count}
            href={(n) => `/app/usuarios${pageQuery(filters, n)}`}
          />
        </>
      )}
    </>
  );
}
