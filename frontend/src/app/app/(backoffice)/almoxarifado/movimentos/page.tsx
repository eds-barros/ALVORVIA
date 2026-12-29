import { ArrowLeftRight } from "lucide-react";
import type { Metadata } from "next";

import { PageHeader } from "@/components/layout/page-header";
import { MovementTable } from "@/components/supplies/movements";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterBar } from "@/components/ui/filter-bar";
import { Input } from "@/components/ui/input";
import { Pagination } from "@/components/ui/pagination";
import { Select } from "@/components/ui/select";
import {
  isUuid,
  PAGE_SIZE,
  pageParam,
  pageQuery,
  param,
  type SearchParams,
} from "@/lib/server/params";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";
import {
  KINDS,
  MOVEMENTS,
  SUPPLIES,
  VIEW_STOCK,
  type StockLocation,
  type StockMovementPage,
} from "@/lib/supplies";

export const metadata: Metadata = { title: "Movimentos do estoque" };

const DATE = /^\d{4}-\d{2}-\d{2}$/;

/** Entradas, saídas, transferências, contagens e entregas (RF-SUP-001). */
export default async function MovementsPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requireModule(access, "supplies");
  requirePermission(access, VIEW_STOCK);
  const date = (name: string) => {
    const value = param(params, name, 10);
    return DATE.test(value) ? value : "";
  };
  const location = param(params, "location", 40);
  const kind = param(params, "kind", 10);
  const filters = {
    q: param(params, "q"),
    location: isUuid(location) ? location : "",
    kind: kind in KINDS ? kind : "",
    date_from: date("date_from"),
    date_to: date("date_to"),
  };
  const page = pageParam(params);
  const [data, locations] = await Promise.all([
    loadOrRedirect<StockMovementPage>(`supplies/movements/${pageQuery(filters, page)}`),
    loadOrRedirect<StockLocation[]>("supplies/locations/"),
  ]);
  return (
    <>
      <PageHeader
        title="Movimentos"
        description="Tudo o que mudou o saldo, com quem registrou. Nada pode ser alterado ou apagado."
        breadcrumbs={[{ label: "Estoque", href: SUPPLIES }, { label: "Movimentos" }]}
      />
      <FilterBar clearHref={MOVEMENTS}>
        <label className="flex flex-col gap-1 text-sm sm:w-56">
          <span className="font-medium">Item, nota ou observação</span>
          <Input name="q" defaultValue={filters.q} maxLength={120} autoComplete="off" />
        </label>
        {locations.length > 1 ? (
          <label className="flex flex-col gap-1 text-sm sm:w-56">
            <span className="font-medium">Local</span>
            <Select name="location" defaultValue={filters.location}>
              <option value="">Todos</option>
              {locations.map((x) => (
                <option key={x.id} value={x.id}>
                  {x.name}, {x.unit_name}
                </option>
              ))}
            </Select>
          </label>
        ) : null}
        <label className="flex flex-col gap-1 text-sm sm:w-40">
          <span className="font-medium">Tipo</span>
          <Select name="kind" defaultValue={filters.kind}>
            <option value="">Todos</option>
            {Object.entries(KINDS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </Select>
        </label>
        <label className="flex flex-col gap-1 text-sm sm:w-40">
          <span className="font-medium">De</span>
          <Input type="date" name="date_from" defaultValue={filters.date_from} />
        </label>
        <label className="flex flex-col gap-1 text-sm sm:w-40">
          <span className="font-medium">Até</span>
          <Input type="date" name="date_to" defaultValue={filters.date_to} />
        </label>
      </FilterBar>
      {data.count === 0 ? (
        <EmptyState
          icon={ArrowLeftRight}
          title="Nenhum movimento"
          description="As entradas e saídas aparecem aqui assim que são registradas."
        />
      ) : (
        <>
          <MovementTable items={data.results} />
          <Pagination
            page={page}
            pageSize={PAGE_SIZE}
            total={data.count}
            href={(n) => `${MOVEMENTS}${pageQuery(filters, n)}`}
          />
        </>
      )}
    </>
  );
}
