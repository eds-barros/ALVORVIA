import { ClipboardCheck } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterBar } from "@/components/ui/filter-bar";
import { Pagination } from "@/components/ui/pagination";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import { formatDate } from "@/lib/format";
import { CHANGES, changeStatus, fieldList, type ChangePage, type ChangeRow } from "@/lib/my-data";
import { param, queryString, type SearchParams } from "@/lib/server/params";
import { getTenantAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Alterações pedidas" };

const PAGE_SIZE = 25;

function role(row: ChangeRow): string {
  if (row.registration_number) return `Aluno, RA ${row.registration_number}`;
  return row.wards.length ? `Responsável por ${row.wards.join(", ")}` : "";
}

/** Fila de alterações cadastrais pedidas no portal, da mais antiga para a mais nova (T-114). */
export default async function PersonChangesPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requirePermission(access, "people.person.manage");
  const closed = param(params, "status", 10) === "closed";
  const page = Math.max(1, Number.parseInt(param(params, "page", 6), 10) || 1);
  const query = (n: number) =>
    queryString({ status: closed ? "closed" : "", page: n > 1 ? String(n) : "" });
  const data = await loadOrRedirect<ChangePage>(`people/change-requests/${query(page)}`);

  return (
    <>
      <PageHeader
        title="Alterações pedidas"
        description="Mudanças de nome, nascimento, documentos e filiação pedidas no portal."
        breadcrumbs={[{ label: "Pessoas", href: "/app/pessoas" }, { label: "Alterações pedidas" }]}
      />
      <FilterBar clearHref={CHANGES}>
        <label className="flex flex-col gap-1 text-sm sm:w-48">
          <span className="font-medium">Situação</span>
          <Select name="status" defaultValue={closed ? "closed" : "pending"}>
            <option value="pending">Aguardando</option>
            <option value="closed">Encerradas</option>
          </Select>
        </label>
      </FilterBar>
      {data.count === 0 ? (
        <EmptyState
          icon={ClipboardCheck}
          title={closed ? "Nenhuma alteração encerrada" : "Nenhuma alteração aguardando"}
          description={
            closed
              ? "As alterações aprovadas e recusadas ficam aqui."
              : "Quando uma família pedir mudança de nome ou documento no portal, ela aparece aqui."
          }
        />
      ) : (
        <>
          <Table caption="Alterações cadastrais pedidas">
            <THead>
              <tr>
                <Th>Pessoa</Th>
                <Th>Dados</Th>
                <Th>Quem pediu</Th>
                <Th>{closed ? "Decidida em" : "Pedida em"}</Th>
                <Th>Situação</Th>
              </tr>
            </THead>
            <TBody>
              {data.results.map((r) => {
                const status = changeStatus(r.status);
                return (
                  <tr key={r.id}>
                    <Td className="min-w-48">
                      <Link
                        href={`${CHANGES}/${r.id}`}
                        className="text-link font-medium underline-offset-2 hover:underline"
                      >
                        {r.person_name}
                      </Link>
                      <span className="text-text-muted block text-xs">{role(r)}</span>
                    </Td>
                    <Td className="min-w-40">{fieldList(r.field_names)}</Td>
                    <Td>{r.is_self ? "A própria pessoa" : r.requester_name}</Td>
                    <Td className="whitespace-nowrap">
                      {formatDate(closed ? r.decided_at : r.created_at)}
                    </Td>
                    <Td>
                      <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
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
            href={(n) => `${CHANGES}${query(n)}`}
          />
        </>
      )}
    </>
  );
}
