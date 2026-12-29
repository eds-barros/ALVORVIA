import { PackageCheck } from "lucide-react";
import type { Metadata } from "next";

import { PageHeader } from "@/components/layout/page-header";
import { RequestList } from "@/components/supplies/requests";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterBar } from "@/components/ui/filter-bar";
import { Pagination } from "@/components/ui/pagination";
import { Select } from "@/components/ui/select";
import { PAGE_SIZE, pageParam, pageQuery, param, type SearchParams } from "@/lib/server/params";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";
import {
  REQUEST_STATUS,
  REQUESTS,
  SUPPLIES,
  VIEW_STOCK,
  type StockLocation,
  type SupplyRequestPage,
} from "@/lib/supplies";

export const metadata: Metadata = { title: "Requisições de material" };

/** Requisições das unidades do perfil, para entregar ou recusar (RF-SUP-001). */
export default async function RequestsPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requireModule(access, "supplies");
  requirePermission(access, VIEW_STOCK);
  const status = param(params, "status", 10);
  const filters = { status: status in REQUEST_STATUS ? status : "" };
  const page = pageParam(params);
  const [data, locations] = await Promise.all([
    loadOrRedirect<SupplyRequestPage>(`supplies/requests/${pageQuery(filters, page)}`),
    loadOrRedirect<StockLocation[]>("supplies/locations/"),
  ]);
  return (
    <>
      <PageHeader
        title="Requisições"
        description="Pedidos de material das unidades do seu perfil."
        breadcrumbs={[{ label: "Estoque", href: SUPPLIES }, { label: "Requisições" }]}
      />
      <FilterBar clearHref={REQUESTS}>
        <label className="flex flex-col gap-1 text-sm sm:w-48">
          <span className="font-medium">Situação</span>
          <Select name="status" defaultValue={filters.status}>
            <option value="">Todas</option>
            {Object.entries(REQUEST_STATUS).map(([value, x]) => (
              <option key={value} value={value}>
                {x.label}
              </option>
            ))}
          </Select>
        </label>
      </FilterBar>
      {data.count === 0 ? (
        <EmptyState
          icon={PackageCheck}
          title={filters.status ? "Nenhuma requisição nesta situação" : "Nenhuma requisição"}
          description="Professores e funcionários pedem em Pedir material, e os pedidos chegam aqui."
        />
      ) : (
        <>
          <RequestList items={data.results} locations={locations} />
          <Pagination
            page={page}
            pageSize={PAGE_SIZE}
            total={data.count}
            href={(n) => `${REQUESTS}${pageQuery(filters, n)}`}
          />
        </>
      )}
    </>
  );
}
