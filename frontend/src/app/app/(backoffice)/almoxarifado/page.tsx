import { ArrowLeftRight, Boxes, MapPin, Package } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import type { ReactNode } from "react";

import { PageHeader } from "@/components/layout/page-header";
import { MovementDialog, StockTable } from "@/components/supplies/stock";
import { Button } from "@/components/ui/button";
import { CountUp } from "@/components/ui/count-up";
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
  ITEMS,
  LOCATIONS,
  MANAGE_STOCK,
  MOVEMENTS,
  REQUESTS,
  SUPPLIES,
  VIEW_STOCK,
  type StockItem,
  type StockLocation,
  type StockPage,
} from "@/lib/supplies";

export const metadata: Metadata = { title: "Estoque" };

const SITUATIONS = [
  { value: "low", label: "Repor" },
  { value: "empty", label: "Sem saldo" },
];

function Total({ label, value, href }: { label: string; value: number; href: string }) {
  return (
    <Link
      href={href}
      className="border-border bg-surface hover:bg-surface-muted rounded-md border px-4 py-3"
    >
      <span className="text-text-muted block text-sm">{label}</span>
      <span className="block text-xl font-semibold tabular-nums">
        <CountUp value={value} />
      </span>
    </Link>
  );
}

const Shortcut = ({ href, children }: { href: string; children: ReactNode }) => (
  <Button asChild variant="secondary">
    <Link href={href}>{children}</Link>
  </Button>
);

/** Saldo do almoxarifado por item e local (RF-SUP-001). */
export default async function StockHomePage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requireModule(access, "supplies");
  requirePermission(access, VIEW_STOCK);
  const canManage = access.permissions.includes(MANAGE_STOCK);
  const location = param(params, "location", 40);
  const situation = param(params, "situation", 10);
  const filters = {
    q: param(params, "q"),
    location: isUuid(location) ? location : "",
    category: param(params, "category", 60),
    situation: SITUATIONS.some((x) => x.value === situation) ? situation : "",
  };
  const page = pageParam(params);
  const [data, items, locations] = await Promise.all([
    loadOrRedirect<StockPage>(`supplies/stock/${pageQuery(filters, page)}`),
    loadOrRedirect<StockItem[]>("supplies/items/"),
    loadOrRedirect<StockLocation[]>("supplies/locations/"),
  ]);
  const isFiltered = Object.values(filters).some(Boolean);

  return (
    <>
      <PageHeader
        title="Estoque"
        description="Saldo de cada item nos locais das unidades do seu perfil."
        actions={
          <>
            <Shortcut href={MOVEMENTS}>
              <ArrowLeftRight aria-hidden="true" />
              Movimentos
            </Shortcut>
            <Shortcut href={ITEMS}>
              <Boxes aria-hidden="true" />
              Itens
            </Shortcut>
            <Shortcut href={LOCATIONS}>
              <MapPin aria-hidden="true" />
              Locais
            </Shortcut>
            {canManage ? <MovementDialog items={items} locations={locations} /> : null}
          </>
        }
      />
      <div className="mb-4 grid gap-3 sm:max-w-3xl sm:grid-cols-3">
        <Total label="Itens a repor" value={data.totals.low} href={`${SUPPLIES}?situation=low`} />
        <Total
          label="Itens sem saldo"
          value={data.totals.empty}
          href={`${SUPPLIES}?situation=empty`}
        />
        <Total
          label="Requisições aguardando"
          value={data.totals.pending_requests}
          href={`${REQUESTS}?status=pending`}
        />
      </div>
      <FilterBar clearHref={SUPPLIES}>
        <label className="flex flex-col gap-1 text-sm sm:w-56">
          <span className="font-medium">Item</span>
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
        {data.categories.length > 0 ? (
          <label className="flex flex-col gap-1 text-sm sm:w-44">
            <span className="font-medium">Categoria</span>
            <Select name="category" defaultValue={filters.category}>
              <option value="">Todas</option>
              {data.categories.map((x) => (
                <option key={x}>{x}</option>
              ))}
            </Select>
          </label>
        ) : null}
        <label className="flex flex-col gap-1 text-sm sm:w-40">
          <span className="font-medium">Situação</span>
          <Select name="situation" defaultValue={filters.situation}>
            <option value="">Todas</option>
            {SITUATIONS.map((x) => (
              <option key={x.value} value={x.value}>
                {x.label}
              </option>
            ))}
          </Select>
        </label>
      </FilterBar>
      {data.count === 0 ? (
        <EmptyState
          icon={Package}
          title={isFiltered ? "Nada com estes filtros" : "O estoque está vazio"}
          description={
            isFiltered
              ? "Mude ou limpe os filtros."
              : canManage
                ? "Cadastre os itens e os locais e registre a primeira entrada."
                : "A Secretaria cadastra os itens e registra as entradas."
          }
        />
      ) : (
        <>
          <StockTable levels={data.results} items={items} locations={locations} />
          <Pagination
            page={page}
            pageSize={PAGE_SIZE}
            total={data.count}
            href={(n) => `${SUPPLIES}${pageQuery(filters, n)}`}
          />
        </>
      )}
    </>
  );
}
