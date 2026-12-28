import { BellRing, CheckCircle2 } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { ReminderButton } from "@/components/finance/reminder-button";
import { PageHeader } from "@/components/layout/page-header";
import { ExportButtons } from "@/components/reports/export-buttons";
import { Button } from "@/components/ui/button";
import { CountUp } from "@/components/ui/count-up";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterBar } from "@/components/ui/filter-bar";
import { Input } from "@/components/ui/input";
import { Pagination } from "@/components/ui/pagination";
import { Select } from "@/components/ui/select";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import {
  DELAY_BUCKETS,
  DELINQUENCY,
  DUNNING,
  FINANCE,
  formatPercent,
  noticeLabel,
  type Delinquency,
} from "@/lib/finance";
import { formatDate, formatMoney } from "@/lib/format";
import { canExport, reportPath } from "@/lib/reports";
import { isUuid, param, queryString, type SearchParams } from "@/lib/server/params";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Inadimplência" };

const PAGE_SIZE = 25;

function Figure({ label, value, hint }: { label: string; value: string; hint: string }) {
  return (
    <div className="bg-surface px-4 py-3">
      <dt className="text-text-muted text-sm">{label}</dt>
      <dd className="text-xl font-semibold tabular-nums">
        <CountUp value={value} />
        <span className="text-text-muted block text-xs font-normal">{hint}</span>
      </dd>
    </div>
  );
}

/** Parcelas vencidas por responsável e por faixa de atraso (T-151). */
export default async function DelinquencyPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requireModule(access, "finance");
  requirePermission(access, "finance.delinquency.view");
  const can = (permission: string) => access.permissions.includes(permission);
  const canList = can("finance.installment.view");
  const canRemind = can("finance.dunning.manage");
  const unit = param(params, "unit", 40);
  const filters = { q: param(params, "q"), unit: isUuid(unit) ? unit : "" };
  const page = Math.max(1, Number.parseInt(param(params, "page", 6), 10) || 1);
  const data = await loadOrRedirect<Delinquency>(
    `finance/delinquency/${queryString({ ...filters, page: page > 1 ? String(page) : "" })}`,
  );
  const isFiltered = Object.values(filters).some(Boolean);
  const listHref = (name: string) => `${FINANCE}${queryString({ q: name, status: "overdue" })}`;

  return (
    <>
      <PageHeader
        title="Inadimplência"
        description="Parcelas vencidas, agrupadas por quem paga."
        breadcrumbs={[
          canList ? { label: "Financeiro", href: FINANCE } : { label: "Financeiro" },
          { label: "Inadimplência" },
        ]}
        actions={
          canRemind ? (
            <Button asChild variant="secondary">
              <Link href={DUNNING}>
                <BellRing aria-hidden="true" />
                Régua de cobrança
              </Link>
            </Button>
          ) : undefined
        }
      />
      <FilterBar clearHref={DELINQUENCY}>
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
      </FilterBar>
      {data.count === 0 ? (
        <EmptyState
          icon={CheckCircle2}
          title={
            isFiltered ? "Nenhuma parcela vencida com estes filtros" : "Nenhuma parcela vencida"
          }
          description={
            isFiltered ? "Mude ou limpe os filtros." : "Todos os responsáveis estão em dia."
          }
        />
      ) : (
        <>
          <dl className="border-border bg-border mb-4 grid gap-px overflow-hidden rounded-md border sm:max-w-3xl sm:grid-cols-3">
            <Figure
              label="Total vencido"
              value={formatMoney(data.amount)}
              hint={`${data.installments} parcela(s) de ${data.count} responsável(is)`}
            />
            <Figure
              label="Com multa e juros"
              value={formatMoney(data.updated_amount)}
              hint="Para pagamento hoje"
            />
            <Figure
              label="Taxa de inadimplência"
              value={formatPercent(data.rate)}
              hint="Do que venceu em 12 meses, sem saldos importados"
            />
          </dl>
          {canExport(access, "delinquency") ? (
            <ExportButtons
              path={reportPath("finance/reports/delinquency", filters)}
              report="Inadimplência"
              withVerb
              className="mb-6"
            />
          ) : null}
          <h2 className="mb-2 text-base font-semibold">Por tempo de atraso</h2>
          <dl className="border-border bg-border mb-6 grid grid-cols-2 gap-px overflow-hidden rounded-md border lg:grid-cols-4">
            {data.buckets.map((bucket, index) => (
              <Figure
                key={DELAY_BUCKETS[index]}
                label={DELAY_BUCKETS[index] ?? ""}
                value={formatMoney(bucket.amount)}
                hint={`${bucket.installments} parcela(s)`}
              />
            ))}
          </dl>
          <Table caption="Responsáveis com parcelas vencidas">
            <THead>
              <tr>
                <Th>Responsável</Th>
                <Th>Maior atraso</Th>
                <Th className="text-right">Vencido</Th>
                <Th className="text-right">Para pagar hoje</Th>
                <Th>Último lembrete</Th>
                {canRemind ? <Th>Ações</Th> : null}
              </tr>
            </THead>
            <TBody>
              {data.results.map((d) => (
                <tr key={d.payer_id}>
                  <Td className="min-w-48">
                    {canList ? (
                      <Link
                        href={listHref(d.payer_name)}
                        className="text-link font-medium underline-offset-2 hover:underline"
                      >
                        {d.payer_name}
                      </Link>
                    ) : (
                      <span className="font-medium">{d.payer_name}</span>
                    )}
                    <span className="text-text-muted block text-xs">
                      Aluno(s): {d.students.join(", ")}
                    </span>
                  </Td>
                  <Td className="whitespace-nowrap">
                    {d.max_delay} {d.max_delay === 1 ? "dia" : "dias"}
                    <span className="text-text-muted block text-xs">
                      {d.installments} parcela(s)
                    </span>
                  </Td>
                  <Td className="text-right whitespace-nowrap tabular-nums">
                    {formatMoney(d.amount)}
                  </Td>
                  <Td className="text-right font-medium whitespace-nowrap tabular-nums">
                    {formatMoney(d.updated_amount)}
                  </Td>
                  <Td className="whitespace-nowrap">
                    {d.last_notice ? (
                      <>
                        {formatDate(d.last_notice.sent_on)}
                        <span className="text-text-muted block text-xs">
                          {noticeLabel(d.last_notice.outcome)}
                        </span>
                      </>
                    ) : (
                      "Nenhum"
                    )}
                  </Td>
                  {canRemind ? (
                    <Td>
                      <ReminderButton debtor={d} />
                    </Td>
                  ) : null}
                </tr>
              ))}
            </TBody>
          </Table>
          <Pagination
            page={page}
            pageSize={PAGE_SIZE}
            total={data.count}
            href={(n) =>
              `${DELINQUENCY}${queryString({ ...filters, page: n > 1 ? String(n) : "" })}`
            }
          />
        </>
      )}
    </>
  );
}
