import { Building2, ChartColumn, Receipt, Tags } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { PayableDialog } from "@/components/finance/payable-form";
import { PayableTable } from "@/components/finance/payable-table";
import { PageHeader } from "@/components/layout/page-header";
import { ExportButtons } from "@/components/reports/export-buttons";
import { Button } from "@/components/ui/button";
import { CountUp } from "@/components/ui/count-up";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterBar } from "@/components/ui/filter-bar";
import { Input } from "@/components/ui/input";
import { Pagination } from "@/components/ui/pagination";
import { Select } from "@/components/ui/select";
import { FINANCE } from "@/lib/finance";
import { formatMoney } from "@/lib/format";
import {
  CASH_FLOW,
  CATEGORIES,
  PAYABLE_FILTERS,
  PAYABLES,
  SUPPLIERS,
  type PayableOptions,
  type PayablePage,
} from "@/lib/payables";
import { canExport, reportPath } from "@/lib/reports";
import { isUuid, param, queryString, type SearchParams } from "@/lib/server/params";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Contas a pagar" };

const PAGE_SIZE = 25;
const DATE = /^\d{4}-\d{2}-\d{2}$/;

function Total({ label, value, count }: { label: string; value: string; count: number }) {
  return (
    <div className="border-border bg-surface rounded-md border px-4 py-3">
      <dt className="text-text-muted text-sm">{label}</dt>
      <dd className="text-xl font-semibold tabular-nums">
        <CountUp value={formatMoney(value)} />
        <span className="text-text-muted block text-xs font-normal">
          {count === 1 ? "1 conta" : `${count} contas`}
        </span>
      </dd>
    </div>
  );
}

/** Contas a pagar das unidades do perfil, com aprovação e pagamento (RF-FIN-010). */
export default async function PayablesPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requireModule(access, "finance");
  requirePermission(access, "finance.payable.view");
  const can = (permission: string) => access.permissions.includes(permission);
  const canManage = can("finance.payable.manage");
  const date = (name: string) => {
    const value = param(params, name, 10);
    return DATE.test(value) ? value : "";
  };
  const id = (name: string) => {
    const value = param(params, name, 40);
    return isUuid(value) ? value : "";
  };
  const status = param(params, "status", 20);
  const filters = {
    q: param(params, "q"),
    unit: id("unit"),
    category: id("category"),
    status: PAYABLE_FILTERS.some((f) => f.value === status) ? status : "",
    due_from: date("due_from"),
    due_to: date("due_to"),
  };
  const page = Math.max(1, Number.parseInt(param(params, "page", 6), 10) || 1);
  const [data, options] = await Promise.all([
    loadOrRedirect<PayablePage>(
      `finance/payables/${queryString({ ...filters, page: page > 1 ? String(page) : "" })}`,
    ),
    canManage ? loadOrRedirect<PayableOptions>("finance/payables/options/") : undefined,
  ]);
  const isFiltered = Object.values(filters).some(Boolean);

  return (
    <>
      <PageHeader
        title="Contas a pagar"
        description="Despesas das unidades do seu perfil. O pagamento é feito no banco e registrado aqui."
        breadcrumbs={[
          can("finance.installment.view")
            ? { label: "Financeiro", href: FINANCE }
            : { label: "Financeiro" },
          { label: "Contas a pagar" },
        ]}
        actions={
          <>
            {can("finance.cashflow.view") ? (
              <Button asChild variant="secondary">
                <Link href={CASH_FLOW}>
                  <ChartColumn aria-hidden="true" />
                  Fluxo de caixa
                </Link>
              </Button>
            ) : null}
            <Button asChild variant="secondary">
              <Link href={SUPPLIERS}>
                <Building2 aria-hidden="true" />
                Fornecedores
              </Link>
            </Button>
            <Button asChild variant="secondary">
              <Link href={CATEGORIES}>
                <Tags aria-hidden="true" />
                Categorias
              </Link>
            </Button>
            {options ? <PayableDialog options={options} /> : null}
          </>
        }
      />
      <FilterBar clearHref={PAYABLES}>
        <label className="flex flex-col gap-1 text-sm sm:w-64">
          <span className="font-medium">Fornecedor, descrição ou documento</span>
          <Input name="q" defaultValue={filters.q} maxLength={120} autoComplete="off" />
        </label>
        {data.units.length > 1 ? (
          <label className="flex flex-col gap-1 text-sm sm:w-44">
            <span className="font-medium">Unidade</span>
            <Select name="unit" defaultValue={filters.unit}>
              <option value="">Todas</option>
              {data.units.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.name}
                </option>
              ))}
            </Select>
          </label>
        ) : null}
        <label className="flex flex-col gap-1 text-sm sm:w-44">
          <span className="font-medium">Categoria</span>
          <Select name="category" defaultValue={filters.category}>
            <option value="">Todas</option>
            {data.categories.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </Select>
        </label>
        <label className="flex flex-col gap-1 text-sm sm:w-48">
          <span className="font-medium">Situação</span>
          <Select name="status" defaultValue={filters.status}>
            <option value="">Todas</option>
            {PAYABLE_FILTERS.map((f) => (
              <option key={f.value} value={f.value}>
                {f.label}
              </option>
            ))}
          </Select>
        </label>
        <label className="flex flex-col gap-1 text-sm sm:w-40">
          <span className="font-medium">Vence de</span>
          <Input type="date" name="due_from" defaultValue={filters.due_from} />
        </label>
        <label className="flex flex-col gap-1 text-sm sm:w-40">
          <span className="font-medium">Vence até</span>
          <Input type="date" name="due_to" defaultValue={filters.due_to} />
        </label>
      </FilterBar>
      {data.count === 0 ? (
        <EmptyState
          icon={Receipt}
          title={isFiltered ? "Nenhuma conta com estes filtros" : "Nenhuma conta lançada"}
          description={
            isFiltered
              ? "Mude ou limpe os filtros."
              : canManage
                ? "Cadastre o fornecedor e a categoria e lance a primeira conta."
                : "O Financeiro lança as contas; as de valor alto aparecem aqui para aprovação."
          }
        />
      ) : (
        <>
          <dl className="mb-4 grid gap-3 sm:max-w-3xl sm:grid-cols-3">
            <Total
              label="Não pagas"
              value={data.totals.unpaid_amount}
              count={data.totals.unpaid_count}
            />
            <Total
              label="Vencidas"
              value={data.totals.overdue_amount}
              count={data.totals.overdue_count}
            />
            <Total
              label="Aguardando aprovação"
              value={data.totals.pending_amount}
              count={data.totals.pending_count}
            />
          </dl>
          {canExport(access, "payables") ? (
            <ExportButtons
              path={reportPath("finance/reports/payables", filters)}
              report="Contas a pagar"
              withVerb
              className="mb-4"
            />
          ) : null}
          <PayableTable
            items={data.results}
            showUnit={data.units.length > 1}
            {...(options ? { options } : {})}
          />
          <Pagination
            page={page}
            pageSize={PAGE_SIZE}
            total={data.count}
            href={(n) => `${PAYABLES}${queryString({ ...filters, page: n > 1 ? String(n) : "" })}`}
          />
        </>
      )}
    </>
  );
}
