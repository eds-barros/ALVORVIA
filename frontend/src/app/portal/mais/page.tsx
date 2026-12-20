import type { Metadata } from "next";
import { headers } from "next/headers";

import { PreferencesForm } from "@/components/communication/announcements";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { components } from "@/lib/api/schema";
import { institutionUrl, type PortalContext } from "@/lib/portal";
import { getTenantAccess, loadOrRedirect } from "@/lib/server/session";

export const metadata: Metadata = { title: "Mais" };

type Preference = components["schemas"]["Preference"];

/** Instituições do usuário e preferências de notificação. */
export default async function PortalMorePage() {
  const [access, context, head] = await Promise.all([
    getTenantAccess(),
    loadOrRedirect<PortalContext>("portal/context/"),
    headers(),
  ]);
  const preferences = access.modules.includes("communication")
    ? await loadOrRedirect<Preference[]>("communication/preferences/")
    : null;
  const proto = head.get("x-forwarded-proto") ?? "https";
  const current = new URL(`${proto}://${head.get("host") ?? "localhost"}`);

  return (
    <>
      <PageHeader title="Mais" description={context.display_name} />
      <div className="flex flex-col gap-4">
        <Card>
          <CardHeader>
            <CardTitle>Minhas instituições</CardTitle>
            <CardDescription>Cada instituição pede o seu próprio acesso.</CardDescription>
          </CardHeader>
          <CardContent>
            <ul className="flex flex-col gap-2 text-sm">
              {context.institutions.map((i) => (
                <li key={i.domain}>
                  {i.current ? (
                    <span className="font-medium">{i.name} (atual)</span>
                  ) : (
                    <a
                      href={institutionUrl(i.domain, current)}
                      className="text-primary font-medium underline-offset-4 hover:underline"
                    >
                      {i.name}
                    </a>
                  )}
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
        {preferences ? (
          <Card>
            <CardHeader>
              <CardTitle>Notificações</CardTitle>
              <CardDescription>
                Os avisos continuam no portal mesmo com os canais desligados.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <PreferencesForm preferences={preferences} />
            </CardContent>
          </Card>
        ) : null}
      </div>
    </>
  );
}
