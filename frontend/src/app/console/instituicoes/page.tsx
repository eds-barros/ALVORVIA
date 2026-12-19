import { Building2, Plus } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { Field } from "@/components/ui/field";
import { FilterBar } from "@/components/ui/filter-bar";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { formatDate } from "@/lib/format";
import { TENANT_STATUSES, tenantStatus } from "@/lib/labels";
import { param, queryString, type SearchParams } from "@/lib/server/params";
import { getPlatformAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Instituições" };

type TenantPage = components["schemas"]["PaginatedTenantList"];

/** T-050: instituições (tenants) e situação. Sem dados pessoais dos tenants. */
export default async function TenantsPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getPlatformAccess(), searchParams]);
  requirePermission(access, "platform.tenant.view");
  const search = param(params, "search", 100);
  const status = param(params, "status", 20);
  const pageNumber = /^\d{1,5}$/.test(param(params, "page")) ? param(params, "page") : "";
  const data = await loadOrRedirect<TenantPage>(
    `platform/tenants/${queryString({ search, status, page: pageNumber })}`,
  );
  const current = Number(pageNumber || "1");
  const pageLink = (page: number) =>
    `/console/instituicoes${queryString({ search, status, page: String(page) })}`;

  return (
    <>
      <PageHeader
        title="Instituições"
        description={`${data.count} instituição(ões)`}
        actions={
          access.permissions.includes("platform.tenant.manage") ? (
            <Button asChild>
              <Link href="/console/instituicoes/nova">
                <Plus aria-hidden="true" />
                Provisionar
              </Link>
            </Button>
          ) : undefined
        }
      />
      <FilterBar clearHref="/console/instituicoes">
        <Field id="search" label="Buscar por nome ou subdomínio" optional className="sm:w-72">
          {(control) => <Input {...control} name="search" type="search" defaultValue={search} />}
        </Field>
        <Field id="status" label="Situação" optional className="sm:w-56">
          {(control) => (
            <Select {...control} name="status" defaultValue={status}>
              <option value="">Todas</option>
              {TENANT_STATUSES.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </Select>
          )}
        </Field>
      </FilterBar>
      {data.results.length === 0 ? (
        <EmptyState
          icon={Building2}
          title="Nenhuma instituição encontrada"
          description="Ajuste os filtros ou provisione uma nova instituição."
        />
      ) : (
        <Table caption="Instituições">
          <THead>
            <tr>
              <Th>Instituição</Th>
              <Th>Plano</Th>
              <Th>Situação</Th>
              <Th>Desde</Th>
            </tr>
          </THead>
          <TBody>
            {data.results.map((tenant) => {
              const label = tenantStatus(tenant.status ?? "provisioning");
              return (
                <tr key={tenant.id}>
                  <Td>
                    <a
                      href={`/console/instituicoes/${tenant.id}`}
                      className="text-link font-medium underline-offset-2 hover:underline"
                    >
                      {tenant.display_name}
                    </a>
                    <span className="text-text-muted block font-mono text-xs">{tenant.slug}</span>
                  </Td>
                  <Td>{tenant.plan}</Td>
                  <Td>
                    <StatusBadge tone={label.tone}>{label.label}</StatusBadge>
                  </Td>
                  <Td>{formatDate(tenant.activated_at ?? tenant.created_at)}</Td>
                </tr>
              );
            })}
          </TBody>
        </Table>
      )}
      {data.previous || data.next ? (
        <nav aria-label="Paginação" className="mt-4 flex justify-between gap-2">
          {data.previous ? (
            <Button asChild variant="secondary">
              <a href={pageLink(current - 1)}>Anterior</a>
            </Button>
          ) : (
            <span />
          )}
          {data.next ? (
            <Button asChild variant="secondary">
              <a href={pageLink(current + 1)}>Próxima</a>
            </Button>
          ) : null}
        </nav>
      ) : null}
    </>
  );
}
