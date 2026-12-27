import type { Metadata } from "next";

import { CashFlowChart, CashFlowTable, ExpensesByCategory } from "@/components/finance/cash-flow";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { FilterBar } from "@/components/ui/filter-bar";
import { Select } from "@/components/ui/select";
import { FINANCE } from "@/lib/finance";
import { todayIso } from "@/lib/format";
import { CASH_FLOW, PAYABLES, type CashFlow } from "@/lib/payables";
import { isUuid, param, queryString, type SearchParams } from "@/lib/server/params";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Fluxo de caixa" };

/** Entradas e saídas, de dois meses atrás até três à frente (RF-FIN-010). */
export default async function CashFlowPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requireModule(access, "finance");
  requirePermission(access, "finance.cashflow.view");
  const raw = param(params, "unit", 40);
  const unit = isUuid(raw) ? raw : "";
  const data = await loadOrRedirect<CashFlow>(`finance/cash-flow/${queryString({ unit })}`);
  return (
    <>
      <PageHeader
        title="Fluxo de caixa"
        description="O que entrou, o que saiu e o que ainda vence, de dois meses atrás até três à frente."
        breadcrumbs={[
          access.permissions.includes("finance.installment.view")
            ? { label: "Financeiro", href: FINANCE }
            : { label: "Financeiro" },
          ...(access.permissions.includes("finance.payable.view")
            ? [{ label: "Contas a pagar", href: PAYABLES }]
            : []),
          { label: "Fluxo de caixa" },
        ]}
      />
      {data.units.length > 1 ? (
        <FilterBar clearHref={CASH_FLOW}>
          <label className="flex flex-col gap-1 text-sm sm:w-48">
            <span className="font-medium">Unidade</span>
            <Select name="unit" defaultValue={unit}>
              <option value="">Todas</option>
              {data.units.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.name}
                </option>
              ))}
            </Select>
          </label>
        </FilterBar>
      ) : null}
      <div className="flex flex-col gap-6">
        <Card>
          <CardHeader>
            <CardTitle>Entradas e saídas por mês</CardTitle>
            <CardDescription>
              A parte com contorno ainda não aconteceu: vence no mês e segue em aberto.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <CashFlowChart months={data.months} />
          </CardContent>
        </Card>
        <div>
          <CashFlowTable months={data.months} currentMonth={todayIso().slice(0, 7)} />
          <p className="text-text-muted mt-2 max-w-prose text-sm">
            O saldo previsto é o do mês, sem o dinheiro que já estava no banco. Contas aguardando
            aprovação entram em A pagar.
          </p>
        </div>
        <Card className="max-w-3xl">
          <CardHeader>
            <CardTitle>Despesas por categoria</CardTitle>
            <CardDescription>
              Contas dos mesmos seis meses, pelo mês da despesa, sem multa nem desconto.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {data.categories.length === 0 ? (
              <p className="text-text-muted text-sm">Nenhuma conta lançada neste período.</p>
            ) : (
              <ExpensesByCategory items={data.categories} />
            )}
          </CardContent>
        </Card>
      </div>
    </>
  );
}
