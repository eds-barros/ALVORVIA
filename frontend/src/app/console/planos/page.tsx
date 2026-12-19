import type { Metadata } from "next";

import { PlanModulesDialog } from "@/components/console/plan-modules";
import { PageHeader } from "@/components/layout/page-header";
import { InlineAlert } from "@/components/ui/inline-alert";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { formatMoney } from "@/lib/format";
import { getPlatformAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Planos e módulos" };

type Plan = components["schemas"]["Plan"];
type Module = components["schemas"]["Module"];

/** Planos, faixas e módulos incluídos (RF-PLT-003). */
export default async function PlansPage() {
  const access = await getPlatformAccess();
  requirePermission(access, "platform.plan.view");
  const canManage = access.permissions.includes("platform.plan.manage");
  const [plans, modules] = await Promise.all([
    loadOrRedirect<Plan[]>("platform/plans/"),
    loadOrRedirect<Module[]>("platform/modules/"),
  ]);
  const moduleName = (code: string) => modules.find((m) => m.code === code)?.name ?? code;

  return (
    <>
      <PageHeader title="Planos e módulos" />
      {plans.length === 0 ? (
        <InlineAlert tone="info" title="Nenhum plano cadastrado">
          Os planos e preços comerciais ainda não foram definidos (A VALIDAR).
        </InlineAlert>
      ) : (
        <Table caption="Planos">
          <THead>
            <tr>
              <Th>Plano</Th>
              <Th>Alunos ativos</Th>
              <Th>Mensalidade</Th>
              <Th>Módulos</Th>
              <Th>Situação</Th>
              {canManage ? <Th>Ações</Th> : null}
            </tr>
          </THead>
          <TBody>
            {plans.map((plan) => (
              <tr key={plan.id}>
                <Td>
                  {plan.name}
                  <span className="text-text-muted block font-mono text-xs">{plan.code}</span>
                </Td>
                <Td>até {plan.max_active_students.toLocaleString("pt-BR")}</Td>
                <Td>{formatMoney(plan.monthly_price)}</Td>
                <Td>{plan.modules.map(moduleName).join(", ") || "—"}</Td>
                <Td>
                  <StatusBadge tone={plan.is_active === false ? "neutral" : "success"}>
                    {plan.is_active === false ? "Inativo" : "Ativo"}
                  </StatusBadge>
                </Td>
                {canManage ? (
                  <Td>
                    <PlanModulesDialog
                      planId={plan.id}
                      planName={plan.name}
                      modules={modules.map((m) => ({
                        code: m.code,
                        name: m.name,
                        is_core: m.is_core ?? false,
                      }))}
                      selected={plan.modules}
                    />
                  </Td>
                ) : null}
              </tr>
            ))}
          </TBody>
        </Table>
      )}
    </>
  );
}
