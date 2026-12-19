import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { AuditTrail } from "@/components/audit/audit-trail";
import { PageHeader } from "@/components/layout/page-header";
import { InlineAlert } from "@/components/ui/inline-alert";
import { loadAudit } from "@/lib/server/audit";
import type { SearchParams } from "@/lib/server/params";
import { getPlatformAccess, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Auditoria da plataforma" };

/** Trilha do schema público: tenants, planos, faturas e logins no Console (ADR-0024). */
export default async function PlatformAuditPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getPlatformAccess(), searchParams]);
  requirePermission(access, "platform.audit.view");
  const result = await loadAudit("platform/audit/entries/", params);
  if (!result.ok && result.status === 401) redirect("/login");

  return (
    <>
      <PageHeader
        title="Auditoria da plataforma"
        description="Ações da equipe da plataforma no Console. A trilha de cada instituição fica no backoffice dela."
      />
      {result.ok ? (
        <AuditTrail
          page={result.page}
          filters={result.filters}
          basePath="/console/auditoria"
          exportHref={`/api/bff/platform/audit/entries/export${result.query}`}
        />
      ) : (
        <InlineAlert tone="danger" title="Consulta não realizada">
          {result.message}{" "}
          <a href="/console/auditoria" className="font-medium underline">
            Limpar filtros
          </a>
        </InlineAlert>
      )}
    </>
  );
}
