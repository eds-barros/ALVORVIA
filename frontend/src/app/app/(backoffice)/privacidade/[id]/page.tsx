import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { PageHeader } from "@/components/layout/page-header";
import { FileButtons } from "@/components/privacy/file-buttons";
import { ErasureReview, RequestActions } from "@/components/privacy/request-actions";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { InlineAlert } from "@/components/ui/inline-alert";
import { StatusBadge } from "@/components/ui/status-badge";
import { formatDate, formatDateTime } from "@/lib/format";
import {
  isRunning,
  kindLabel,
  MANAGE_REQUESTS,
  PRIVACY,
  requestStatus,
  type RequestDetail,
} from "@/lib/privacy";
import { isUuid } from "@/lib/server/params";
import { getTenantAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Pedido do titular" };

/** Atendimento de um pedido, com o histórico que serve de prova (T-190). */
export default async function PrivacyRequestPage({ params }: { params: Promise<{ id: string }> }) {
  const [access, { id }] = await Promise.all([getTenantAccess(), params]);
  requirePermission(access, MANAGE_REQUESTS);
  if (!isUuid(id)) notFound();
  const request = await loadOrRedirect<RequestDetail>(`privacy/requests/${id}/`);
  const status = requestStatus(request.status);
  const running = isRunning(request.status);
  const canOpenPerson = request.subject_exists && access.permissions.includes("people.person.view");
  const facts: { label: string; value: React.ReactNode }[] = [
    {
      label: "Titular",
      value: canOpenPerson ? (
        <Link
          href={`/app/pessoas/${request.subject_person_id}`}
          className="text-link font-medium underline-offset-2 hover:underline"
        >
          {request.subject_name}
        </Link>
      ) : (
        request.subject_name
      ),
    },
    {
      label: "Quem pediu",
      value: request.requester_name || "Recebido pela escola",
    },
    { label: "Recebido em", value: formatDateTime(request.created_at) },
    running
      ? { label: "Responder até", value: formatDate(request.due_date) }
      : { label: "Encerrado em", value: formatDateTime(request.closed_at) },
  ];

  return (
    <>
      <PageHeader
        title={kindLabel(request.kind)}
        description={`Protocolo ${request.protocol}`}
        breadcrumbs={[{ label: "Privacidade", href: PRIVACY }, { label: request.protocol }]}
        actions={
          <StatusBadge tone={request.is_overdue ? "danger" : status.tone}>
            {request.is_overdue ? "Fora do prazo" : status.label}
          </StatusBadge>
        }
      />
      <div className="flex max-w-4xl flex-col gap-4">
        {running && !request.requester_is_entitled ? (
          <InlineAlert tone="danger" title="Quem pediu não pode mais receber estes dados">
            O vínculo com o titular deixou de valer depois do pedido. Recuse e explique o motivo.
          </InlineAlert>
        ) : null}
        {request.review_notes.map((note) => (
          <InlineAlert key={note} tone="warning" title="Confira antes de responder">
            {note}
          </InlineAlert>
        ))}
        <Card>
          <CardHeader>
            <CardTitle>Pedido</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <dl className="grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-4">
              {facts.map((f) => (
                <div key={f.label}>
                  <dt className="text-text-muted">{f.label}</dt>
                  <dd className="break-words">{f.value}</dd>
                </div>
              ))}
            </dl>
            {request.details ? (
              <p className="text-sm break-words whitespace-pre-line">{request.details}</p>
            ) : null}
            {running ? <RequestActions request={request} /> : null}
          </CardContent>
        </Card>
        {request.kind === "erasure" && (running || request.erasure) ? (
          <Card>
            <CardHeader>
              <CardTitle>{request.erasure ? "O que foi feito" : "Antes de eliminar"}</CardTitle>
            </CardHeader>
            <CardContent>
              <ErasureReview request={request} />
            </CardContent>
          </Card>
        ) : null}
        {request.has_report ? (
          <Card>
            <CardHeader>
              <CardTitle>Relatório do titular</CardTitle>
            </CardHeader>
            <CardContent className="flex flex-col gap-3">
              <p className="text-text-muted text-sm">
                {request.result_expires_at
                  ? `Os arquivos são eliminados em ${formatDateTime(request.result_expires_at)}.`
                  : "Confira o conteúdo. O titular só recebe os arquivos depois da resposta."}
              </p>
              <FileButtons path={`privacy/requests/${request.id}`} protocol={request.protocol} />
            </CardContent>
          </Card>
        ) : null}
        {request.resolution ? (
          <Card>
            <CardHeader>
              <CardTitle>Resposta ao titular</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-sm break-words whitespace-pre-line">{request.resolution}</p>
            </CardContent>
          </Card>
        ) : null}
        <Card>
          <CardHeader>
            <CardTitle>Histórico</CardTitle>
          </CardHeader>
          <CardContent>
            <ol className="divide-border divide-y text-sm">
              {request.events.map((e) => (
                <li key={`${e.kind}-${e.created_at}`} className="py-2 first:pt-0 last:pb-0">
                  <span className="font-medium">{e.title}</span>
                  <span className="text-text-muted block">
                    {formatDateTime(e.created_at)}, {e.actor_name || "sistema"}
                  </span>
                  {e.note ? <span className="block break-words">{e.note}</span> : null}
                </li>
              ))}
            </ol>
          </CardContent>
        </Card>
      </div>
    </>
  );
}
