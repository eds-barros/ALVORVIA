import type { Metadata } from "next";

import { PageHeader } from "@/components/layout/page-header";
import { OccurrenceTypes } from "@/components/pedagogical/occurrence-types";
import { MANAGE_OCCURRENCES, OCCURRENCES, type OccurrenceType } from "@/lib/occurrences";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Tipos de ocorrência" };

/** Cadastro dos tipos de ocorrência (RF-EAD-002). */
export default async function OccurrenceTypesPage() {
  const access = await getTenantAccess();
  requireModule(access, "academic");
  requirePermission(access, MANAGE_OCCURRENCES);
  return (
    <>
      <PageHeader
        title="Tipos de ocorrência"
        breadcrumbs={[{ label: "Ocorrências", href: OCCURRENCES }, { label: "Tipos" }]}
      />
      <OccurrenceTypes
        items={await loadOrRedirect<OccurrenceType[]>("pedagogical/occurrence-types/")}
      />
    </>
  );
}
