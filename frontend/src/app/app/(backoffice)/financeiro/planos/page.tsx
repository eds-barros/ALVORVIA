import { ListChecks, Plus } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import { FINANCE, PLANS, type PaymentPlan } from "@/lib/finance";
import { formatMoney } from "@/lib/format";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Planos de pagamento" };

/** Planos de pagamento por unidade, período e série (T-152). */
export default async function PlansPage() {
  const access = await getTenantAccess();
  requireModule(access, "finance");
  requirePermission(access, "finance.plan.manage");
  const rows = await loadOrRedirect<PaymentPlan[]>("finance/plans/");
  return (
    <>
      <PageHeader
        title="Planos de pagamento"
        description="Valor, número de parcelas e vencimento de cada série."
        breadcrumbs={[{ label: "Financeiro", href: FINANCE }, { label: "Planos de pagamento" }]}
        actions={
          <Button asChild>
            <Link href={`${PLANS}/novo`}>
              <Plus aria-hidden="true" />
              Novo plano
            </Link>
          </Button>
        }
      />
      {rows.length === 0 ? (
        <EmptyState
          icon={ListChecks}
          title="Nenhum plano de pagamento"
          description="Sem plano, a matrícula é efetivada sem gerar parcelas. Crie o primeiro e escolha as séries."
        />
      ) : (
        <Table caption="Planos de pagamento">
          <THead>
            <tr>
              <Th>Plano</Th>
              <Th>Uso</Th>
              <Th>Condições</Th>
              <Th>Séries</Th>
              <Th>Situação</Th>
            </tr>
          </THead>
          <TBody>
            {rows.map((p) => (
              <tr key={p.id}>
                <Td>
                  <Link
                    href={`${PLANS}/${p.id}`}
                    className="text-link font-medium underline-offset-2 hover:underline"
                  >
                    {p.name}
                  </Link>
                  <span className="text-text-muted block text-xs">
                    {p.unit_name} · {p.period_name}
                  </span>
                </Td>
                <Td>{p.is_option ? "Opção na rematrícula" : "Principal"}</Td>
                <Td>
                  {p.installments_count}x de {formatMoney(p.installment_amount)}
                  <span className="text-text-muted block text-xs">
                    Total de {formatMoney(p.total_amount)} · vence no dia {p.due_day}
                  </span>
                </Td>
                <Td>{p.levels.map((x) => x.name).join(", ")}</Td>
                <Td>
                  <StatusBadge tone={p.is_active ? "success" : "neutral"}>
                    {p.is_active ? "Ativo" : "Inativo"}
                  </StatusBadge>
                  {p.is_in_use ? (
                    <span className="text-text-muted block text-xs">Em uso</span>
                  ) : null}
                </Td>
              </tr>
            ))}
          </TBody>
        </Table>
      )}
    </>
  );
}
