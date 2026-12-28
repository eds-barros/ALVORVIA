import { BadgePercent, FileWarning, ListChecks, QrCode, Settings, Wallet } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { InstallmentTable } from "@/components/finance/installment-table";
import { PageHeader } from "@/components/layout/page-header";
import { ExportButtons } from "@/components/reports/export-buttons";
import { Button } from "@/components/ui/button";
import { CountUp } from "@/components/ui/count-up";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterBar } from "@/components/ui/filter-bar";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Pagination } from "@/components/ui/pagination";
import { Select } from "@/components/ui/select";
import {
  CHARGES,
  DISCOUNTS,
  FINANCE,
  GATEWAY,
  INSTALLMENT_FILTERS,
  PENDING,
  PLANS,
  type InstallmentPage,
} from "@/lib/finance";
import { formatMoney } from "@/lib/format";
import { canExport, reportPath } from "@/lib/reports";
import { isUuid, param, queryString, type SearchParams } from "@/lib/server/params";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Financeiro" };

const PAGE_SIZE = 25;
const DATE = /^\d{4}-\d{2}-\d{2}$/;

function Total({ label, value, count }: { label: string; value: string; count: number }) {
  return (
    <div className="border-border bg-surface rounded-md border px-4 py-3">
      <dt className="text-text-muted text-sm">{label}</dt>
      <dd className="text-xl font-semibold tabular-nums">
        <CountUp value={formatMoney(value)} />
        <span className="text-text-muted block text-xs font-normal">{count} parcela(s)</span>
      </dd>
    </div>
  );
}

/** Parcelas das unidades do perfil, com filtros e totais (T-150). */
export default async function FinancePage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requireModule(access, "finance");
  requirePermission(access, "finance.installment.view");
  const can = (permission: string) => access.permissions.includes(permission);
  const date = (name: string) => {
    const value = param(params, name, 10);
    return DATE.test(value) ? value : "";
  };
  const unit = param(params, "unit", 40);
  const status = param(params, "status", 20);
  const filters = {
    q: param(params, "q"),
    unit: isUuid(unit) ? unit : "",
    status: INSTALLMENT_FILTERS.some((f) => f.value === status) ? status : "",
    due_from: date("due_from"),
    due_to: date("due_to"),
  };
  const page = Math.max(1, Number.parseInt(param(params, "page", 6), 10) || 1);
  const data = await loadOrRedirect<InstallmentPage>(
    `finance/installments/${queryString({ ...filters, page: page > 1 ? String(page) : "" })}`,
  );
  const isFiltered = Object.values(filters).some(Boolean);

  return (
    <>
      <PageHeader
        title="Financeiro"
        description="Parcelas dos alunos nas unidades do seu perfil."
        actions={
          <>
            <Button asChild variant="secondary">
              <Link href={PENDING}>
                <FileWarning aria-hidden="true" />
                Matrículas sem parcelas
              </Link>
            </Button>
            <Button asChild variant="secondary">
              <Link href={DISCOUNTS}>
                <BadgePercent aria-hidden="true" />
                Descontos
              </Link>
            </Button>
            {can("finance.payment.manage") ? (
              <Button asChild variant="secondary">
                <Link href={CHARGES}>
                  <QrCode aria-hidden="true" />
                  Cobranças a resolver
                </Link>
              </Button>
            ) : null}
            {can("finance.gateway.manage") ? (
              <Button asChild variant="secondary">
                <Link href={GATEWAY}>
                  <Settings aria-hidden="true" />
                  Gateway
                </Link>
              </Button>
            ) : null}
            {can("finance.plan.manage") ? (
              <Button asChild variant="secondary">
                <Link href={PLANS}>
                  <ListChecks aria-hidden="true" />
                  Planos de pagamento
                </Link>
              </Button>
            ) : null}
          </>
        }
      />
      <FilterBar clearHref={FINANCE}>
        <label className="flex flex-col gap-1 text-sm sm:w-64">
          <span className="font-medium">Aluno, RA ou responsável</span>
          <Input name="q" defaultValue={filters.q} maxLength={120} autoComplete="off" />
        </label>
        {data.units.length > 1 ? (
          <label className="flex flex-col gap-1 text-sm sm:w-48">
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
        <label className="flex flex-col gap-1 text-sm sm:w-40">
          <span className="font-medium">Situação</span>
          <Select name="status" defaultValue={filters.status}>
            <option value="">Todas</option>
            {INSTALLMENT_FILTERS.map((f) => (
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
          icon={Wallet}
          title={isFiltered ? "Nenhuma parcela com estes filtros" : "Nenhuma parcela gerada"}
          description={
            isFiltered
              ? "Mude ou limpe os filtros."
              : "As parcelas nascem quando a matrícula é efetivada e a série tem um plano de pagamento ativo."
          }
        />
      ) : (
        <>
          <dl className="mb-4 grid gap-3 sm:max-w-3xl sm:grid-cols-3">
            <Total
              label="Em aberto"
              value={data.totals.open_amount}
              count={data.totals.open_count}
            />
            <Total
              label="Vencidas"
              value={data.totals.overdue_amount}
              count={data.totals.overdue_count}
            />
            <Total
              label="Recebido"
              value={data.totals.paid_amount}
              count={data.totals.paid_count}
            />
          </dl>
          {canExport(access, "installments") ? (
            <ExportButtons
              path={reportPath("finance/reports/installments", filters)}
              report="Parcelas"
              withVerb
              className="mb-4"
            />
          ) : null}
          {data.totals.review_count > 0 && filters.status !== "review" ? (
            <InlineAlert
              tone="warning"
              title={`${data.totals.review_count} parcela(s) paga(s) a revisar`}
              className="mb-4"
            >
              A matrícula mudou depois do pagamento e pode haver valor a devolver.{" "}
              <Link href={`${FINANCE}?status=review`} className="text-link underline">
                Ver parcelas
              </Link>
            </InlineAlert>
          ) : null}
          <InstallmentTable
            items={data.results}
            showStudent
            linkEnrollment={
              access.modules.includes("enrollment") && can("enrollment.enrollment.view")
            }
          />
          <Pagination
            page={page}
            pageSize={PAGE_SIZE}
            total={data.count}
            href={(n) => `${FINANCE}${queryString({ ...filters, page: n > 1 ? String(n) : "" })}`}
          />
        </>
      )}
    </>
  );
}
