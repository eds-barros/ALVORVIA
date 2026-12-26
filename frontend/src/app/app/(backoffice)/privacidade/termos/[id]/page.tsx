import { Users } from "lucide-react";
import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { PageHeader } from "@/components/layout/page-header";
import { RevokeConsent } from "@/components/privacy/terms";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Pagination } from "@/components/ui/pagination";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import { formatDate, formatDateTime } from "@/lib/format";
import { MANAGE_CONSENTS, TERMS, type ConsentPage, type ConsentTerm } from "@/lib/privacy";
import { isUuid, param, queryString, type SearchParams } from "@/lib/server/params";
import { getTenantAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Termo" };

const PAGE_SIZE = 25;

/** Texto de uma versão e quem a aceitou. */
export default async function TermPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<SearchParams>;
}) {
  const [access, { id }, search] = await Promise.all([getTenantAccess(), params, searchParams]);
  requirePermission(access, MANAGE_CONSENTS);
  if (!isUuid(id)) notFound();
  const page = Math.max(1, Number.parseInt(param(search, "page", 6), 10) || 1);
  const query = (n: number) => queryString({ page: n > 1 ? String(n) : "" });
  const [terms, data] = await Promise.all([
    loadOrRedirect<ConsentTerm[]>("privacy/terms/"),
    loadOrRedirect<ConsentPage>(`privacy/terms/${id}/consents/${query(page)}`),
  ]);
  const term = terms.find((t) => t.id === id);
  if (!term) notFound();

  return (
    <>
      <PageHeader
        title={term.purpose}
        description={`Versão ${term.version}, publicada em ${formatDate(term.published_at)}`}
        breadcrumbs={[
          { label: "Termos e autorizações", href: TERMS },
          { label: `Versão ${term.version}` },
        ]}
      />
      <Card className="mb-6 max-w-4xl">
        <CardHeader>
          <CardTitle>Texto apresentado</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-sm break-words whitespace-pre-line">{term.body}</p>
        </CardContent>
      </Card>
      {data.count === 0 ? (
        <EmptyState
          icon={Users}
          title="Ninguém aceitou esta versão ainda"
          description="As famílias autorizam no portal, em Mais, Privacidade."
        />
      ) : (
        <>
          <Table caption="Consentimentos desta versão">
            <THead>
              <tr>
                <Th>Titular</Th>
                <Th>Quem autorizou</Th>
                <Th>Autorizado em</Th>
                <Th>Situação</Th>
                <Th>Ações</Th>
              </tr>
            </THead>
            <TBody>
              {data.results.map((c) => (
                <tr key={c.id}>
                  <Td className="min-w-40 font-medium">{c.subject_name}</Td>
                  <Td className="min-w-40">{c.granted_by_name}</Td>
                  <Td className="whitespace-nowrap">{formatDateTime(c.granted_at)}</Td>
                  <Td>
                    <StatusBadge tone={c.revoked_at ? "neutral" : "success"}>
                      {c.revoked_at ? `Revogado em ${formatDate(c.revoked_at)}` : "Em vigor"}
                    </StatusBadge>
                  </Td>
                  <Td>{c.revoked_at ? null : <RevokeConsent id={c.id} name={c.subject_name} />}</Td>
                </tr>
              ))}
            </TBody>
          </Table>
          <Pagination
            page={page}
            pageSize={PAGE_SIZE}
            total={data.count}
            href={(n) => `${TERMS}/${id}${query(n)}`}
          />
        </>
      )}
    </>
  );
}
