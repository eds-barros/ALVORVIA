import type { Metadata } from "next";

import { PlanForm } from "@/components/finance/plan-form";
import type { PlanOptions } from "@/lib/finance";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Novo plano de pagamento" };

/** Cria um plano de pagamento, com simulação (T-152). */
export default async function NewPlanPage() {
  const access = await getTenantAccess();
  requireModule(access, "finance");
  requirePermission(access, "finance.plan.manage");
  return <PlanForm options={await loadOrRedirect<PlanOptions>("finance/options/")} />;
}
