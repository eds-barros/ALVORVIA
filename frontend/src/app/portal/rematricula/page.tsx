import { RefreshCw } from "lucide-react";
import type { Metadata } from "next";

import { PageHeader } from "@/components/layout/page-header";
import { ReEnrollmentCard } from "@/components/portal/re-enrollment";
import { EmptyState } from "@/components/ui/empty-state";
import type { components } from "@/lib/api/schema";
import { getTenantAccess, loadOrRedirect, requireModule } from "@/lib/server/session";

export const metadata: Metadata = { title: "Rematrícula" };

type Offer = components["schemas"]["PortalReEnrollment"];

/** Rematrícula online dos alunos do responsável financeiro (HU-MAT-004). */
export default async function PortalReEnrollmentPage() {
  requireModule(await getTenantAccess(), "enrollment");
  const offers = await loadOrRedirect<Offer[]>("enrollment/portal/re-enrollments/");
  return (
    <>
      <PageHeader title="Rematrícula" description="Garanta a vaga para o próximo período letivo." />
      {offers.length === 0 ? (
        <EmptyState
          icon={RefreshCw}
          title="Nenhuma rematrícula aberta"
          description="Quando a escola abrir a rematrícula, ela aparece aqui para o responsável financeiro."
        />
      ) : (
        <div className="flex flex-col gap-4">
          {offers.map((offer) => (
            <ReEnrollmentCard key={`${offer.student_id}-${offer.period_name}`} offer={offer} />
          ))}
        </div>
      )}
    </>
  );
}
