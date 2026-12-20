import { Inbox } from "lucide-react";
import type { Metadata } from "next";

import { InboxItemActions } from "@/components/communication/announcements";
import { PageHeader } from "@/components/layout/page-header";
import { PushToggle } from "@/components/portal/push-toggle";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { StatusBadge } from "@/components/ui/status-badge";
import type { components } from "@/lib/api/schema";
import { inboxStatus } from "@/lib/communication";
import { formatDateTime } from "@/lib/format";
import { getTenantAccess, loadOrRedirect, requireModule } from "@/lib/server/session";

export const metadata: Metadata = { title: "Avisos" };

type InboxItem = components["schemas"]["InboxItem"];

/** Avisos da instituição com confirmação de leitura e notificações no celular (RF-POR-004). */
export default async function PortalNoticesPage() {
  const access = await getTenantAccess();
  requireModule(access, "communication");
  const items = await loadOrRedirect<InboxItem[]>("communication/inbox/");

  return (
    <>
      <PageHeader title="Avisos" description="Comunicados da instituição para você." />
      <div className="flex flex-col gap-4">
        <PushToggle />
        {items.length === 0 ? (
          <EmptyState
            icon={Inbox}
            title="Nenhum aviso"
            description="Quando a instituição publicar um aviso para você, ele aparece aqui."
          />
        ) : (
          <ul className="flex flex-col gap-4" aria-label="Avisos">
            {items.map((item) => {
              const status = inboxStatus(item);
              return (
                <li key={item.id}>
                  <Card>
                    <CardHeader className="flex flex-row flex-wrap items-start justify-between gap-2">
                      <div>
                        <CardTitle>{item.title}</CardTitle>
                        <CardDescription>{formatDateTime(item.published_at)}</CardDescription>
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
      </div>
    </>
  );
}
