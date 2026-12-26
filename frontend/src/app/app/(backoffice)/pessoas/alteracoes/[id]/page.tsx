import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import type { ReactNode } from "react";

import { PageHeader } from "@/components/layout/page-header";
import { ChangeActions, ProofButton } from "@/components/people/change-review";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { InlineAlert } from "@/components/ui/inline-alert";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import { formatDateTime } from "@/lib/format";
import {
  CHANGES,
  changeStatus,
  fieldLabel,
  fieldList,
  fieldValue,
  type ChangeDetail,
} from "@/lib/my-data";
import { isUuid } from "@/lib/server/params";
import { getTenantAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Alteração pedida" };

/** Conferência de um pedido: valor atual ao lado do pedido, comprovante e decisão (T-114). */
export default async function PersonChangePage({ params }: { params: Promise<{ id: string }> }) {
  const [access, { id }] = await Promise.all([getTenantAccess(), params]);
  requirePermission(access, "people.person.manage");
  if (!isUuid(id)) notFound();
  const request = await loadOrRedirect<ChangeDetail>(`people/change-requests/${id}/`);
  const status = changeStatus(request.status);
  const pending = request.status === "pending";
  const facts: { label: string; value: ReactNode }[] = [
    {
      label: "Pessoa",
      value: (
        <Link
          href={`/app/pessoas/${request.person_id}`}
          className="text-link font-medium underline-offset-2 hover:underline"
        >
          {request.person_name}
        </Link>
      ),
    },
    { label: "Quem pediu", value: request.is_self ? "A própria pessoa" : request.requester_name },
    { label: "Pedida em", value: formatDateTime(request.created_at) },
    ...(request.decided_at
      ? [
          {
            label: "Encerrada em",
            value: `${formatDateTime(request.decided_at)}${request.decided_by_name ? `, por ${request.decided_by_name}` : ""}`,
          },
        ]
      : []),
  ];

  return (
    <>
      <PageHeader
        title={request.person_name}
        description={`Alteração de ${fieldList(request.field_names)}`}
        breadcrumbs={[
          { label: "Pessoas", href: "/app/pessoas" },
          { label: "Alterações pedidas", href: CHANGES },
          { label: request.person_name },
        ]}
        actions={<StatusBadge tone={status.tone}>{status.label}</StatusBadge>}
      />
      <div className="flex max-w-4xl flex-col gap-4">
        {pending && !request.requester_is_entitled ? (
          <InlineAlert tone="warning" title="Quem pediu não responde mais por esta pessoa">
            O vínculo mudou depois do pedido. Confirme com a família antes de aprovar.
          </InlineAlert>
        ) : null}
        <Card>
          <CardHeader>
            <CardTitle>Pedido</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <dl className="grid gap-3 text-sm sm:grid-cols-3">
              {facts.map((f) => (
                <div key={f.label}>
                  <dt className="text-text-muted">{f.label}</dt>
                  <dd className="break-words">{f.value}</dd>
                </div>
              ))}
            </dl>
            {pending ? (
              <>
                <Table caption="Valores atuais e pedidos">
                  <THead>
                    <tr>
                      <Th>Dado</Th>
                      <Th>Na ficha</Th>
                      <Th>Pedido</Th>
                    </tr>
                  </THead>
                  <TBody>
                    {request.values.map((v) => (
                      <tr key={v.field}>
                        <Td className="whitespace-nowrap">{fieldLabel(v.field)}</Td>
                        <Td className="text-text-muted break-words">
                          {fieldValue(v.field, v.current)}
                        </Td>
                        <Td className="font-medium break-words">
                          {fieldValue(v.field, v.requested)}
                        </Td>
                      </tr>
                    ))}
                  </TBody>
                </Table>
                {request.document ? (
                  <ProofButton document={request.document} />
                ) : (
                  <p className="text-text-muted text-sm">Nenhum comprovante foi enviado.</p>
                )}
                <ChangeActions request={request} />
              </>
            ) : (
              <p className="text-text-muted text-sm">
                Os valores pedidos são apagados quando a alteração é encerrada.
              </p>
            )}
            {request.rejection_reason ? (
              <p className="text-sm break-words">Motivo da recusa: {request.rejection_reason}</p>
            ) : null}
          </CardContent>
        </Card>
      </div>
    </>
  );
}
