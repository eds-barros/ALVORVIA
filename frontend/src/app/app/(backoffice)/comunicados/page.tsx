import { Inbox } from "lucide-react";
import type { Metadata } from "next";

import { InboxItemActions, PreferencesForm } from "@/components/communication/announcements";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { StatusBadge } from "@/components/ui/status-badge";
import type { components } from "@/lib/api/schema";
import { inboxStatus } from "@/lib/communication";
import { formatDateTime } from "@/lib/format";
import { getTenantAccess, loadOrRedirect, requireModule } from "@/lib/server/session";

export const metadata: Metadata = { title: "Meus comunicados" };

type InboxItem = components["schemas"]["InboxItem"];
type Preference = components["schemas"]["Preference"];

/** Caixa de entrada de comunicados do usuário e preferências de notificação (RF-COM-001/003). */
export default async function InboxPage() {
  const access = await getTenantAccess();
  requireModule(access, "communication");
  const [items, preferences] = await Promise.all([
    loadOrRedirect<InboxItem[]>("communication/inbox/"),
    loadOrRedirect<Preference[]>("communication/preferences/"),
  ]);

  return (
    <>
      <PageHeader
        title="Meus comunicados"
        description="Comunicados da instituição enviados para você."
      />
      <div className="flex flex-col gap-6">
        {items.length === 0 ? (
          <EmptyState
            icon={Inbox}
            title="Nenhum comunicado"
            description="Quando a instituição publicar um comunicado para você, ele aparece aqui."
          />
        ) : (
          <ul className="flex flex-col gap-4" aria-label="Comunicados">
            {items.map((item) => {
              const status = inboxStatus(item);
              return (
                <li key={item.id}>
                  <Card>
                    <CardHeader className="flex flex-row flex-wrap items-start justify-between gap-2">
                      <div>
                        <CardTitle>{item.title}</CardTitle>
                        <CardDescription>
                          Publicado em {formatDateTime(item.published_at)}
                        </CardDescription>
                      </div>
                      <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
                    </CardHeader>
                    <CardContent className="flex flex-col gap-4">
                      <p className="text-sm whitespace-pre-line">{item.body}</p>
                      <InboxItemActions item={item} />
                    </CardContent>
                  </Card>
                </li>
              );
            })}
          </ul>
        )}
        <Card>
          <CardHeader>
            <CardTitle>Preferências de notificação</CardTitle>
            <CardDescription>
              Os comunicados continuam nesta página mesmo com os avisos desligados.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <PreferencesForm preferences={preferences} />
          </CardContent>
        </Card>
      </div>
    </>
  );
}
