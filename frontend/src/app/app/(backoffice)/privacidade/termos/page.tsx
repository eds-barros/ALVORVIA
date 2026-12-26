import { FileText } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { PublishTerm, RetireTerm } from "@/components/privacy/terms";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { formatDate } from "@/lib/format";
import { MANAGE_CONSENTS, MANAGE_REQUESTS, PRIVACY, TERMS, type ConsentTerm } from "@/lib/privacy";
import { getTenantAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Termos e autorizações" };

/** Termos de consentimento por finalidade, com as versões (HU-CAD-008). */
export default async function TermsPage() {
  const access = await getTenantAccess();
  requirePermission(access, MANAGE_CONSENTS);
  const terms = await loadOrRedirect<ConsentTerm[]>("privacy/terms/");
  // A API ordena por finalidade e versão, da mais nova para a mais antiga.
  const latest = terms.filter((t, i) => terms[i - 1]?.purpose !== t.purpose);

  return (
    <>
      <PageHeader
        title="Termos e autorizações"
        description="O que a escola só faz com o consentimento da família, como o uso de imagem."
        breadcrumbs={[
          access.permissions.includes(MANAGE_REQUESTS)
            ? { label: "Privacidade", href: PRIVACY }
            : { label: "Privacidade" },
          { label: "Termos e autorizações" },
        ]}
        actions={<PublishTerm />}
      />
      {latest.length === 0 ? (
        <EmptyState
          icon={FileText}
          title="Nenhum termo publicado"
          description="Publique um termo para cada finalidade. Ele aparece no portal das famílias."
        />
      ) : (
        <div className="flex max-w-4xl flex-col gap-4">
          {latest.map((term) => (
            <Card key={term.purpose}>
              <CardHeader>
                <CardTitle>{term.purpose}</CardTitle>
                <CardDescription>
                  {term.is_active ? "Oferecido no portal" : "Fora de uso"}
                </CardDescription>
              </CardHeader>
              <CardContent className="flex flex-col gap-3">
                <ul aria-label={`Versões de ${term.purpose}`} className="text-sm">
                  {terms
                    .filter((t) => t.purpose === term.purpose)
                    .map((t) => (
                      <li key={t.id} className="py-1">
                        <Link
                          href={`${TERMS}/${t.id}`}
                          className="text-link font-medium underline-offset-2 hover:underline"
                        >
                          Versão {t.version}
                        </Link>
                        , de {formatDate(t.published_at)}: {t.active_consents} em vigor e{" "}
                        {t.revoked_consents} revogados
                      </li>
                    ))}
                </ul>
                <div className="flex flex-wrap gap-2">
                  <PublishTerm term={term} />
                  {term.is_active ? <RetireTerm term={term} /> : null}
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </>
  );
}
