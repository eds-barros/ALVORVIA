import { BadgePercent, Tags } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { DiscountList } from "@/components/finance/discounts";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterBar } from "@/components/ui/filter-bar";
import { Select } from "@/components/ui/select";
import { DISCOUNT_TYPES, DISCOUNTS, FINANCE, type DiscountGrant } from "@/lib/finance";
import { param, queryString, type SearchParams } from "@/lib/server/params";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Bolsas e descontos" };

const STATUSES = [
  { value: "pending", label: "Aguardando aprovação" },
  { value: "approved", label: "Aprovados" },
  { value: "rejected", label: "Recusados" },
  { value: "revoked", label: "Encerrados" },
];

/** Descontos concedidos e aprovação por alçada (T-154, HU-MAT-006). */
export default async function DiscountsPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requireModule(access, "finance");
  const can = (permission: string) => access.permissions.includes(permission);
  const canView = can("finance.installment.view");
  // Quem não consulta parcelas entra só com a permissão de aprovar.
  if (!canView) requirePermission(access, "finance.discount.approve");
  const raw = param(params, "status", 20);
  const status = STATUSES.some((s) => s.value === raw) ? raw : "";
  const items = await loadOrRedirect<DiscountGrant[]>(
    `finance/discounts/${queryString({ status })}`,
  );
  return (
    <>
      <PageHeader
        title="Bolsas e descontos"
        description="Descontos acima do limite do Financeiro só valem depois da aprovação da Direção."
        breadcrumbs={[
          canView ? { label: "Financeiro", href: FINANCE } : { label: "Financeiro" },
          { label: "Descontos" },
        ]}
        actions={
          can("finance.plan.manage") ? (
            <Button asChild variant="secondary">
              <Link href={DISCOUNT_TYPES}>
                <Tags aria-hidden="true" />
                Tipos de desconto
              </Link>
            </Button>
          ) : undefined
        }
      />
      <FilterBar clearHref={DISCOUNTS}>
        <label className="flex flex-col gap-1 text-sm sm:w-56">
          <span className="font-medium">Situação</span>
          <Select name="status" defaultValue={status}>
            <option value="">Todas</option>
            {STATUSES.map((s) => (
              <option key={s.value} value={s.value}>
                {s.label}
              </option>
            ))}
          </Select>
        </label>
      </FilterBar>
      {items.length === 0 ? (
        <EmptyState
          icon={BadgePercent}
          title={status ? "Nenhum desconto nesta situação" : "Nenhum desconto concedido"}
          description="O Financeiro concede descontos na tela da matrícula."
        />
      ) : (
        <Card>
          <CardContent>
            <DiscountList
              items={items}
              showStudent
              linkEnrollment={
                access.modules.includes("enrollment") && can("enrollment.enrollment.view")
              }
            />
          </CardContent>
        </Card>
      )}
    </>
  );
}
