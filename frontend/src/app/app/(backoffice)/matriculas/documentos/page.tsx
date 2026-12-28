import { FileCheck2, Settings } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { PendingDocumentsTable } from "@/components/enrollment/pending-documents-table";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { CountUp } from "@/components/ui/count-up";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterBar } from "@/components/ui/filter-bar";
import { Input } from "@/components/ui/input";
import { Pagination } from "@/components/ui/pagination";
import { Select } from "@/components/ui/select";
import type { components } from "@/lib/api/schema";
import { documentStatus, OPEN_DOCUMENT_STATUSES, PENDING_DOCUMENTS } from "@/lib/enrollment";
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

export const metadata: Metadata = { title: "Documentos pendentes" };

type S = components["schemas"];

const oneOf = (value: string, allowed: readonly string[]) => (allowed.includes(value) ? value : "");

/** O que falta entregar, conferir, reenviar ou renovar, de todas as matrículas em vigor (C10.3). */
export default async function PendingDocumentsPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requireModule(access, "enrollment");
  requirePermission(access, "enrollment.enrollment.view");
  const can = (permission: string) => access.permissions.includes(permission);
  const unit = param(params, "unit_id", 40);
  const kind = param(params, "kind", 20);
  const filters = {
    q: param(params, "q", 100),
    unit_id: isUuid(unit) ? unit : "",
    kind: /^[a-z_]+$/.test(kind) ? kind : "",
    situation: oneOf(param(params, "situation", 20), OPEN_DOCUMENT_STATUSES),
    status: oneOf(param(params, "status", 20), ["pending", "active"]),
  };
  const page = pageParam(params);
  const [data, units] = await Promise.all([
    loadOrRedirect<S["PendingDocumentsPage"]>(
      `enrollment/pending-documents/${pageQuery(filters, page)}`,
    ),
    loadOrRedirect<S["UnitOption"][]>("institution/units/options/"),
  ]);
  const filtered = Object.values(filters).some(Boolean);

  return (
    <>
      <PageHeader
        title="Documentos pendentes"
        description="O que falta entregar, conferir, reenviar ou renovar, nas matrículas pendentes e ativas."
        breadcrumbs={[
          { label: "Matrículas", href: "/app/matriculas" },
          { label: "Documentos pendentes" },
        ]}
        actions={
          can("enrollment.settings.manage") ? (
            <Button asChild variant="secondary">
              <Link href="/app/matriculas/configuracao">
                <Settings aria-hidden="true" />
                Documentos exigidos
              </Link>
            </Button>
          ) : undefined
        }
      />
      <dl className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        {OPEN_DOCUMENT_STATUSES.map((status) => (
          <div key={status} className="border-border bg-surface rounded-md border px-4 py-3">
            <dt className="text-text-muted text-sm">{documentStatus(status).label}</dt>
            <dd className="text-xl font-semibold tabular-nums">
              <CountUp value={data.totals[status]} />
            </dd>
          </div>
        ))}
      </dl>
      <FilterBar clearHref={PENDING_DOCUMENTS}>
        <label className="flex flex-col gap-1 text-sm sm:w-64">
          <span className="font-medium">Aluno</span>
          <Input name="q" defaultValue={filters.q} placeholder="Nome ou RA" />
        </label>
        <label className="flex flex-col gap-1 text-sm sm:w-52">
          <span className="font-medium">Unidade</span>
          <Select name="unit_id" defaultValue={filters.unit_id}>
            <option value="">Todas</option>
            {units.map((u) => (
              <option key={u.id} value={u.id}>
                {u.name}
              </option>
            ))}
          </Select>
        </label>
        <label className="flex flex-col gap-1 text-sm sm:w-56">
          <span className="font-medium">Documento</span>
          <Select name="kind" defaultValue={filters.kind}>
            <option value="">Todos</option>
            {data.kinds.map((k) => (
              <option key={k.value} value={k.value}>
                {k.label}
              </option>
            ))}
          </Select>
        </label>
        <label className="flex flex-col gap-1 text-sm sm:w-56">
          <span className="font-medium">Situação do documento</span>
          <Select name="situation" defaultValue={filters.situation}>
            <option value="">Todas</option>
            {OPEN_DOCUMENT_STATUSES.map((status) => (
              <option key={status} value={status}>
                {documentStatus(status).label}
              </option>
            ))}
          </Select>
        </label>
        <label className="flex flex-col gap-1 text-sm sm:w-44">
          <span className="font-medium">Matrícula</span>
          <Select name="status" defaultValue={filters.status}>
            <option value="">Todas</option>
            <option value="pending">Pendente</option>
            <option value="active">Ativa</option>
          </Select>
        </label>
      </FilterBar>
      {data.count === 0 ? (
        <EmptyState
          icon={FileCheck2}
          title={filtered ? "Nada encontrado com esses filtros" : "Nenhum documento pendente"}
          description={
            filtered
              ? "Revise a busca ou limpe os filtros."
              : "Tudo o que a escola exige está conferido ou dispensado. Se a lista de exigências estiver vazia, defina os documentos em Exigências e contrato."
          }
        />
      ) : (
        <>
          <PendingDocumentsTable
            rows={data.results}
            canOpenDocuments={can("people.person.view") && can("people.identity.view")}
          />
          <Pagination
            page={page}
            pageSize={PAGE_SIZE}
            total={data.count}
            href={(n) => `${PENDING_DOCUMENTS}${pageQuery(filters, n)}`}
          />
        </>
      )}
    </>
  );
}
