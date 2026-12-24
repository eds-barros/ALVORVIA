import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { PlanForm } from "@/components/finance/plan-form";
import type { PaymentPlan, PlanOptions } from "@/lib/finance";
import { isUuid } from "@/lib/server/params";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Plano de pagamento" };

/** Altera um plano; com parcelas geradas, só o nome, a situação e as séries mudam (RN-FIN-001). */
export default async function PlanPage({ params }: { params: Promise<{ id: string }> }) {
  const [access, { id }] = await Promise.all([getTenantAccess(), params]);
  requireModule(access, "finance");
  requirePermission(access, "finance.plan.manage");
  if (!isUuid(id)) notFound();
  const [plan, options] = await Promise.all([
    loadOrRedirect<PaymentPlan>(`finance/plans/${id}/`),
    loadOrRedirect<PlanOptions>("finance/options/"),
  ]);
  return <PlanForm plan={plan} options={options} />;
}
