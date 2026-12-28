import { MessageSquareWarning } from "lucide-react";
import type { Metadata } from "next";
import { cookies } from "next/headers";

import { PageHeader } from "@/components/layout/page-header";
import { PortalOccurrenceCard } from "@/components/pedagogical/portal-occurrences";
import { EmptyState } from "@/components/ui/empty-state";
import { selectedStudent, STUDENT_COOKIE, type PortalContext } from "@/lib/portal";
import { loadPortalOccurrences } from "@/lib/server/occurrences";
import { getTenantAccess, loadOrRedirect, requireModule } from "@/lib/server/session";

export const metadata: Metadata = { title: "Ocorrências" };

/** Ocorrências comunicadas pela escola sobre o aluno selecionado (RF-EAD-002). */
export default async function PortalOccurrencesPage() {
  const [access, context, jar] = await Promise.all([
    getTenantAccess(),
    loadOrRedirect<PortalContext>("portal/context/"),
    cookies(),
  ]);
  requireModule(access, "academic");
  const student = selectedStudent(context.students, jar.get(STUDENT_COOKIE)?.value);
  const items = student ? await loadPortalOccurrences(student.id) : null;
  return (
    <>
      <PageHeader title="Ocorrências" {...(student ? { description: student.name } : {})} />
      {items === null ? (
        <EmptyState
          icon={MessageSquareWarning}
          title="Só o responsável legal vê as ocorrências"
          description="O aluno maior de idade vê as próprias. Se você é o responsável legal, peça à secretaria para conferir o cadastro."
        />
      ) : items.length === 0 ? (
        <EmptyState
          icon={MessageSquareWarning}
          title="Nenhuma ocorrência"
          description="Se a escola comunicar alguma, ela aparece aqui e você recebe um aviso."
        />
      ) : (
        <div className="flex flex-col gap-4">
          {items.map((item) => (
            <PortalOccurrenceCard key={item.id} item={item} />
          ))}
        </div>
      )}
    </>
  );
}
