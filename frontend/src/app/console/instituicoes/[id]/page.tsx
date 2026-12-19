import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { CreateInvoiceForm, InvoiceStatusButtons } from "@/components/console/invoices";
import { RetryProvisioningForm, TenantStatusActions } from "@/components/console/tenant-actions";
import { TenantModules, type ModuleRow } from "@/components/console/tenant-modules";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { InlineAlert } from "@/components/ui/inline-alert";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { formatDate, formatMoney } from "@/lib/format";
import { invoiceStatus, tenantStatus } from "@/lib/labels";
import { isUuid } from "@/lib/server/params";
import { getPlatformAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Instituição" };

type Tenant = components["schemas"]["Tenant"];
type TenantModulesBody = components["schemas"]["TenantModules"];
type Module = components["schemas"]["Module"];
type Plan = components["schemas"]["Plan"];
type InvoicePage = components["schemas"]["PaginatedInvoiceList"];

export default async function TenantDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const [access, { id }] = await Promise.all([getPlatformAccess(), params]);
  requirePermission(access, "platform.tenant.view");
  if (!isUuid(id)) notFound();
  const can = (permission: string) => access.permissions.includes(permission);

  const [tenant, modules, catalog, plans, invoices] = await Promise.all([
    loadOrRedirect<Tenant>(`platform/tenants/${id}/`),
    can("platform.plan.view")
      ? loadOrRedirect<TenantModulesBody>(`platform/tenants/${id}/modules/`)
      : Promise.resolve(null),
    can("platform.plan.view") ? loadOrRedirect<Module[]>("platform/modules/") : Promise.resolve([]),
    can("platform.plan.view") ? loadOrRedirect<Plan[]>("platform/plans/") : Promise.resolve([]),
    can("platform.invoice.view")
      ? loadOrRedirect<InvoicePage>(`platform/tenants/${id}/invoices/`)
      : Promise.resolve(null),
  ]);
  const status = tenant.status ?? "provisioning";
  const label = tenantStatus(status);
  const planModules = plans.find((plan) => plan.code === tenant.plan)?.modules ?? [];
  const rows: ModuleRow[] = modules
    ? catalog.map((module) => {
        const override = modules.overrides.find((o) => o.module === module.code);
        return {
          code: module.code,
          name: module.name,
          is_core: module.is_core ?? false,
          inPlan: planModules.includes(module.code),
          effective: modules.effective.includes(module.code),
          override: override ? override.enabled : null,
          reason: override?.reason ?? "",
        };
      })
    : [];

  return (
    <>
      <PageHeader
        title={tenant.display_name}
        breadcrumbs={[
          { label: "Instituições", href: "/console/instituicoes" },
          { label: tenant.display_name },
        ]}
        actions={<StatusBadge tone={label.tone}>{label.label}</StatusBadge>}
      />
      <div className="flex flex-col gap-6">
        {status === "provisioning" ? (
          <InlineAlert tone="info" title="Provisionamento em andamento">
            O ambiente está sendo criado. Recarregue a página em instantes; ao final, o
            administrador recebe o convite por e-mail.
          </InlineAlert>
        ) : null}

        <Card>
          <CardHeader>
            <CardTitle>Dados da mantenedora</CardTitle>
          </CardHeader>
          <CardContent>
            <dl className="grid gap-3 text-sm sm:grid-cols-2">
              <div>
                <dt className="text-text-muted">Razão social</dt>
                <dd>{tenant.legal_name}</dd>
              </div>
              <div>
                <dt className="text-text-muted">CNPJ</dt>
                <dd>{tenant.cnpj}</dd>
              </div>
              <div>
                <dt className="text-text-muted">Endereços</dt>
                <dd>{tenant.domains.join(", ") || "—"}</dd>
              </div>
              <div>
                <dt className="text-text-muted">Plano</dt>
                <dd>{tenant.plan}</dd>
              </div>
              <div>
                <dt className="text-text-muted">Contato</dt>
                <dd>{tenant.contact_email}</dd>
              </div>
              <div>
                <dt className="text-text-muted">Ativa desde</dt>
                <dd>{formatDate(tenant.activated_at)}</dd>
              </div>
              {tenant.data_retention_until ? (
                <div>
                  <dt className="text-text-muted">Dados retidos até</dt>
                  <dd>{formatDate(tenant.data_retention_until)}</dd>
                </div>
              ) : null}
            </dl>
          </CardContent>
        </Card>

        {can("platform.tenant.manage") && status !== "cancelled" && status !== "provisioning" ? (
          <Card>
            <CardHeader>
              <CardTitle>Situação</CardTitle>
            </CardHeader>
            <CardContent>
              {status === "failed" ? (
                <RetryProvisioningForm tenantId={tenant.id} />
              ) : (
                <TenantStatusActions tenantId={tenant.id} status={status} />
              )}
            </CardContent>
          </Card>
        ) : null}

        {modules ? (
          <section aria-labelledby="modulos" className="flex flex-col gap-3">
            <h2 id="modulos" className="font-semibold">
              Módulos
            </h2>
            <TenantModules
              tenantId={tenant.id}
              rows={rows}
              canManage={can("platform.plan.manage")}
            />
          </section>
        ) : null}

        {invoices ? (
          <section aria-labelledby="faturas" className="flex flex-col gap-3">
            <h2 id="faturas" className="font-semibold">
              Faturas da assinatura
            </h2>
            {invoices.results.length === 0 ? (
              <p className="text-text-muted text-sm">Nenhuma fatura registrada.</p>
            ) : (
              <Table caption="Faturas da assinatura">
                <THead>
                  <tr>
                    <Th>Referência</Th>
                    <Th>Valor</Th>
                    <Th>Alunos ativos</Th>
                    <Th>Vencimento</Th>
                    <Th>Situação</Th>
                    {can("platform.invoice.manage") ? <Th>Ações</Th> : null}
                  </tr>
                </THead>
                <TBody>
                  {invoices.results.map((invoice) => {
                    const state = invoiceStatus(invoice.status);
                    return (
                      <tr key={invoice.id}>
                        <Td>{invoice.reference_month.slice(0, 7)}</Td>
                        <Td>{formatMoney(invoice.amount)}</Td>
                        <Td>{invoice.active_students_snapshot}</Td>
                        <Td>{formatDate(invoice.due_date)}</Td>
                        <Td>
                          <StatusBadge tone={state.tone}>{state.label}</StatusBadge>
                        </Td>
                        {can("platform.invoice.manage") ? (
                          <Td>
                            {invoice.status === "open" ? (
                              <InvoiceStatusButtons tenantId={tenant.id} invoiceId={invoice.id} />
                            ) : null}
                          </Td>
                        ) : null}
                      </tr>
                    );
                  })}
                </TBody>
              </Table>
            )}
            {can("platform.invoice.manage") ? (
              <Card>
                <CardHeader>
                  <CardTitle>Registrar fatura</CardTitle>
                </CardHeader>
                <CardContent>
                  <CreateInvoiceForm tenantId={tenant.id} />
                </CardContent>
              </Card>
            ) : null}
          </section>
        ) : null}
      </div>
    </>
  );
}
