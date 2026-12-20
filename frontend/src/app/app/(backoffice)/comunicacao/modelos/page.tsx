import { FileText } from "lucide-react";
import type { Metadata } from "next";

import { TemplateFormDialog } from "@/components/communication/announcements";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { channelLabel } from "@/lib/communication";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Modelos de mensagem" };

type MessageTemplate = components["schemas"]["MessageTemplate"];

/** Modelos de e-mail e push com variáveis (RF-COM-002). */
export default async function TemplatesPage() {
  const access = await getTenantAccess();
  requireModule(access, "communication");
  requirePermission(access, "communication.template.manage");
  const templates = await loadOrRedirect<MessageTemplate[]>("communication/templates/");

  return (
    <>
      <PageHeader
        title="Modelos de mensagem"
        description="O modelo announcement.published define o e-mail enviado na publicação de comunicados."
        breadcrumbs={[{ label: "Comunicação", href: "/app/comunicacao" }, { label: "Modelos" }]}
        actions={<TemplateFormDialog />}
      />
      {templates.length === 0 ? (
        <EmptyState
          icon={FileText}
          title="Nenhum modelo cadastrado"
          description="Sem modelo, o e-mail usa o texto padrão do sistema."
        />
      ) : (
        <Table caption="Modelos de mensagem">
          <THead>
            <tr>
              <Th>Nome</Th>
              <Th>Código</Th>
              <Th>Canal</Th>
              <Th>Situação</Th>
              <Th>
                <span className="sr-only">Ações</span>
              </Th>
            </tr>
          </THead>
          <TBody>
            {templates.map((t) => (
              <tr key={t.id}>
                <Td>
                  {t.name}
                  <span className="text-text-muted block text-xs">{t.subject}</span>
                </Td>
                <Td className="font-mono text-xs">{t.code}</Td>
                <Td>{channelLabel(t.channel)}</Td>
                <Td>
                  <StatusBadge tone={t.is_active ? "success" : "neutral"}>
                    {t.is_active ? "Ativo" : "Inativo"}
                  </StatusBadge>
                </Td>
                <Td className="text-right">
                  <TemplateFormDialog initial={t} />
                </Td>
              </tr>
            ))}
          </TBody>
        </Table>
      )}
    </>
  );
}
