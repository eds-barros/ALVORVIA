import type { Metadata } from "next";
import { redirect } from "next/navigation";

import { AuditTrail } from "@/components/audit/audit-trail";
import { PageHeader } from "@/components/layout/page-header";
import { InlineAlert } from "@/components/ui/inline-alert";
import { loadAudit } from "@/lib/server/audit";
import type { SearchParams } from "@/lib/server/params";
import { getTenantAccess, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Auditoria" };

/** T-175: trilha de auditoria da instituição (HU-AUD-001). */
export default async function AuditPage({ searchParams }: { searchParams: Promise<SearchParams> }) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requirePermission(access, "audit.entry.view");
  const result = await loadAudit("audit/entries/", params);
  if (!result.ok && result.status === 401) redirect("/login");
  const canExport = access.permissions.includes("audit.entry.export");

  return (
    <>
      <PageHeader
        title="Auditoria"
        description="Quem fez o quê e quando na instituição. Os registros não podem ser alterados."
      />
      {result.ok ? (
        <AuditTrail
          page={result.page}
          filters={result.filters}
          basePath="/app/auditoria"
          exportHref={canExport ? `/api/bff/audit/entries/export${result.query}` : null}
        />
      ) : (
        <InlineAlert tone="danger" title="Consulta não realizada">
          {result.message}{" "}
          <a href="/app/auditoria" className="font-medium underline">
            Limpar filtros
          </a>
        </InlineAlert>
      )}
    </>
  );
}
