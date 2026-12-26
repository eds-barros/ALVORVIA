import type { Metadata } from "next";
import { notFound } from "next/navigation";

import {
  AnnouncementActions,
  AnnouncementFormDialog,
} from "@/components/communication/announcements";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Pagination } from "@/components/ui/pagination";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { announcementStatus, audienceSummary } from "@/lib/communication";
import { formatDate, formatDateTime } from "@/lib/format";
import {
  isUuid,
  type SearchParams,
  PAGE_SIZE,
  type Page,
  pageParam,
  pageQuery,
} from "@/lib/server/params";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Comunicado" };

type Announcement = components["schemas"]["Announcement"];
type AudienceOptions = components["schemas"]["AudienceOptions"];
type RecipientStatus = components["schemas"]["RecipientStatus"];

/** Comunicado: texto, público, publicação e acompanhamento de leitura por destinatário. */
export default async function AnnouncementPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<SearchParams>;
}) {
  const [{ id }, access, query] = await Promise.all([params, getTenantAccess(), searchParams]);
  const filters = {};
  const page = pageParam(query);
  requireModule(access, "communication");
  requirePermission(access, "communication.announcement.view");
  if (!isUuid(id)) notFound();
  const announcement = await loadOrRedirect<Announcement>(`communication/announcements/${id}/`);
  const canManage = access.permissions.includes("communication.announcement.manage");
  const [options, data] = await Promise.all([
    canManage ? loadOrRedirect<AudienceOptions>("communication/audience-options/") : null,
    announcement.status === "draft"
      ? { count: 0, results: [] }
      : loadOrRedirect<Page<RecipientStatus>>(
          `communication/announcements/${id}/recipients/${pageQuery(filters, page)}`,
        ),
  ]);
  const roleNames = Object.fromEntries((options?.roles ?? []).map((r) => [r.id, r.name]));
  const status = announcementStatus(announcement.status);

  return (
    <>
      <PageHeader
        title={announcement.title}
        breadcrumbs={[{ label: "Comunicação", href: "/app/comunicacao" }, { label: "Comunicado" }]}
        actions={
          canManage ? (
            <span className="inline-flex flex-wrap gap-2">
              {announcement.status === "draft" && options ? (
                <AnnouncementFormDialog options={options} initial={announcement} />
              ) : null}
              <AnnouncementActions announcement={announcement} />
            </span>
          ) : undefined
        }
      />
      <div className="flex flex-col gap-6">
        <Card>
          <CardHeader>
            <CardTitle>Comunicado</CardTitle>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <dl className="grid gap-4 text-sm sm:grid-cols-4">
              <div>
                <dt className="text-text-muted">Situação</dt>
                <dd>
                  <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
                </dd>
              </div>
              <div className="sm:col-span-2">
                <dt className="text-text-muted">Público</dt>
                <dd>{audienceSummary(announcement, roleNames)}</dd>
              </div>
              <div>
                <dt className="text-text-muted">Visível até</dt>
                <dd>
                  {announcement.expires_on ? formatDate(announcement.expires_on) : "Sem prazo"}
                </dd>
              </div>
              <div>
                <dt className="text-text-muted">Publicado em</dt>
                <dd>{formatDateTime(announcement.published_at)}</dd>
              </div>
              <div>
                <dt className="text-text-muted">Confirmação de leitura</dt>
                <dd>{announcement.requires_ack ? "Exigida" : "Não exigida"}</dd>
              </div>
              <div>
                <dt className="text-text-muted">E-mail</dt>
                <dd>{announcement.send_email ? "Enviado na publicação" : "Não enviado"}</dd>
              </div>
              <div>
                <dt className="text-text-muted">Leitura</dt>
                <dd>
                  {announcement.status === "draft"
                    ? "—"
                    : `${announcement.read_total} de ${announcement.recipients_total} leram` +
                      (announcement.requires_ack ? ` · ${announcement.ack_total} confirmaram` : "")}
                </dd>
              </div>
            </dl>
            <p className="text-sm whitespace-pre-line">{announcement.body}</p>
          </CardContent>
        </Card>
        {announcement.status === "draft" ? null : (
          <>
            <Table caption="Destinatários">
              <THead>
                <tr>
                  <Th>Destinatário</Th>
                  <Th>Lido em</Th>
                  {announcement.requires_ack ? <Th>Confirmado em</Th> : null}
                </tr>
              </THead>
              <TBody>
                {data.results.map((r) => (
                  <tr key={r.user_id}>
                    <Td>{r.display_name || "Usuário removido"}</Td>
                    <Td>{r.read_at ? formatDateTime(r.read_at) : "Não lido"}</Td>
                    {announcement.requires_ack ? (
                      <Td>{r.acknowledged_at ? formatDateTime(r.acknowledged_at) : "Pendente"}</Td>
                    ) : null}
                  </tr>
                ))}
              </TBody>
            </Table>
            <Pagination
              page={page}
              pageSize={PAGE_SIZE}
              total={data.count}
              href={(n) => `/app/comunicacao/${id}${pageQuery(filters, n)}`}
            />
          </>
        )}
      </div>
    </>
  );
}
