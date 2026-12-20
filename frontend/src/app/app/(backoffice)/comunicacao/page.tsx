import { Megaphone } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { AnnouncementFormDialog } from "@/components/communication/announcements";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { Field } from "@/components/ui/field";
import { FilterBar } from "@/components/ui/filter-bar";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { ANNOUNCEMENT_FILTERS, announcementStatus, audienceSummary } from "@/lib/communication";
import { formatDateTime } from "@/lib/format";
import { param, queryString, type SearchParams } from "@/lib/server/params";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Comunicação" };

type Announcement = components["schemas"]["Announcement"];
type AudienceOptions = components["schemas"]["AudienceOptions"];

/** Comunicados da instituição: rascunhos, publicados e acompanhamento de leitura (RF-COM-001). */
export default async function CommunicationPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requireModule(access, "communication");
  requirePermission(access, "communication.announcement.view");
  const canManage = access.permissions.includes("communication.announcement.manage");
  const canTemplates = access.permissions.includes("communication.template.manage");
  const statusParam = param(params, "status", 12);
  const status = ANNOUNCEMENT_FILTERS.some((f) => f.value === statusParam) ? statusParam : "";
  const [announcements, options] = await Promise.all([
    loadOrRedirect<Announcement[]>(`communication/announcements/${queryString({ status })}`),
    canManage ? loadOrRedirect<AudienceOptions>("communication/audience-options/") : null,
  ]);
  const roleNames = Object.fromEntries((options?.roles ?? []).map((r) => [r.id, r.name]));

  return (
    <>
      <PageHeader
        title="Comunicação"
        description="Comunicados segmentados por unidade, perfil e turma, com confirmação de leitura."
        actions={
          <span className="inline-flex flex-wrap gap-2">
            {canTemplates ? (
              <Button variant="secondary" asChild>
                <Link href="/app/comunicacao/modelos">Modelos de mensagem</Link>
              </Button>
            ) : null}
            {options ? <AnnouncementFormDialog options={options} /> : null}
          </span>
        }
      />
      <FilterBar clearHref="/app/comunicacao">
        <Field id="filter-status" label="Situação" className="sm:w-56">
          {(control) => (
            <Select {...control} name="status" defaultValue={status}>
              {ANNOUNCEMENT_FILTERS.map((f) => (
                <option key={f.value} value={f.value}>
                  {f.label}
                </option>
              ))}
            </Select>
          )}
        </Field>
      </FilterBar>
      {announcements.length === 0 ? (
        <EmptyState
          icon={Megaphone}
          title="Nenhum comunicado encontrado"
          description={canManage ? "Crie um comunicado para começar." : "Ajuste o filtro."}
        />
      ) : (
        <Table caption="Comunicados">
          <THead>
            <tr>
              <Th>Título</Th>
              <Th>Público</Th>
              <Th>Publicado em</Th>
              <Th>Leitura</Th>
              <Th>Situação</Th>
            </tr>
          </THead>
          <TBody>
            {announcements.map((a) => {
              const label = announcementStatus(a.status);
              return (
                <tr key={a.id}>
                  <Td>
                    <Link
                      href={`/app/comunicacao/${a.id}`}
                      className="text-primary font-medium underline-offset-4 hover:underline"
                    >
                      {a.title}
                    </Link>
                  </Td>
                  <Td>{audienceSummary(a, roleNames)}</Td>
                  <Td>{formatDateTime(a.published_at)}</Td>
                  <Td>
                    {a.status === "draft" ? "—" : `${a.read_total} de ${a.recipients_total}`}
                    {a.requires_ack && a.status !== "draft" ? (
                      <span className="text-text-muted block text-xs">
                        {a.ack_total} confirmação(ões)
                      </span>
                    ) : null}
                  </Td>
                  <Td>
                    <StatusBadge tone={label.tone}>{label.label}</StatusBadge>
                  </Td>
                </tr>
              );
            })}
          </TBody>
        </Table>
      )}
    </>
  );
}
