import { FileText, ShieldCheck } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { NewRequest } from "@/components/privacy/new-request";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterBar } from "@/components/ui/filter-bar";
import { Pagination } from "@/components/ui/pagination";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import { formatDate } from "@/lib/format";
import {
  kindLabel,
  MANAGE_CONSENTS,
  MANAGE_REQUESTS,
  PRIVACY,
  requestStatus,
  TERMS,
  type RequestPage,
} from "@/lib/privacy";
import { param, queryString, type SearchParams } from "@/lib/server/params";
import { getTenantAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Privacidade" };

const PAGE_SIZE = 25;
const FILTERS = [
  { value: "running", label: "Em andamento" },
  { value: "overdue", label: "Fora do prazo" },
  { value: "closed", label: "Encerrados" },
] as const;

const EMPTY: Record<(typeof FILTERS)[number]["value"], { title: string; description: string }> = {
  running: {
    title: "Nenhum pedido em andamento",
    description: "Os pedidos feitos no portal aparecem aqui, com o prazo de resposta.",
  },
  overdue: { title: "Nenhum pedido fora do prazo", description: "Todos estão dentro do prazo." },
  closed: { title: "Nenhum pedido encerrado", description: "Pedidos respondidos ficam aqui." },
};

/** Fila de pedidos dos titulares, por prazo (T-190). */
export default async function PrivacyPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requirePermission(access, MANAGE_REQUESTS);
  const wanted = param(params, "status", 10);
  const status = FILTERS.find((f) => f.value === wanted)?.value ?? "running";
  const page = Math.max(1, Number.parseInt(param(params, "page", 6), 10) || 1);
  const query = (n: number) => queryString({ status, page: n > 1 ? String(n) : "" });
  const data = await loadOrRedirect<RequestPage>(`privacy/requests/${query(page)}`);

  return (
    <>
      <PageHeader
        title="Privacidade"
        description="Pedidos de alunos, responsáveis e funcionários sobre os próprios dados."
        actions={
          <>
            {access.permissions.includes(MANAGE_CONSENTS) ? (
              <Button asChild variant="secondary">
                <Link href={TERMS}>
                  <FileText aria-hidden="true" />
                  Termos e autorizações
                </Link>
              </Button>
            ) : null}
            <NewRequest />
          </>
        }
      />
      <FilterBar clearHref={PRIVACY}>
        <label className="flex flex-col gap-1 text-sm sm:w-48">
          <span className="font-medium">Situação</span>
          <Select name="status" defaultValue={status}>
            {FILTERS.map((f) => (
              <option key={f.value} value={f.value}>
                {f.label}
              </option>
            ))}
          </Select>
        </label>
      </FilterBar>
      {data.count === 0 ? (
        <EmptyState icon={ShieldCheck} {...EMPTY[status]} />
      ) : (
        <>
          <Table caption="Pedidos dos titulares">
            <THead>
              <tr>
                <Th>Titular</Th>
                <Th>Pedido</Th>
                <Th>Recebido em</Th>
                <Th>{status === "closed" ? "Encerrado em" : "Responder até"}</Th>
                <Th>Situação</Th>
              </tr>
            </THead>
            <TBody>
              {data.results.map((r) => {
                const badge = requestStatus(r.status);
                return (
                  <tr key={r.id}>
                    <Td className="min-w-48">
                      <Link
                        href={`${PRIVACY}/${r.id}`}
                        className="text-link font-medium underline-offset-2 hover:underline"
                      >
                        {r.subject_name}
                      </Link>
                      <span className="text-text-muted block text-xs">{r.protocol}</span>
                    </Td>
                    <Td className="whitespace-nowrap">{kindLabel(r.kind)}</Td>
                    <Td className="whitespace-nowrap">{formatDate(r.created_at)}</Td>
                    <Td className="whitespace-nowrap">
                      {formatDate(status === "closed" ? r.closed_at : r.due_date)}
                    </Td>
                    <Td>
                      <StatusBadge tone={r.is_overdue ? "danger" : badge.tone}>
                        {r.is_overdue ? "Fora do prazo" : badge.label}
                      </StatusBadge>
                    </Td>
                  </tr>
                );
              })}
            </TBody>
          </Table>
          <Pagination
            page={page}
            pageSize={PAGE_SIZE}
            total={data.count}
            href={(n) => `${PRIVACY}${query(n)}`}
          />
        </>
      )}
    </>
  );
}
