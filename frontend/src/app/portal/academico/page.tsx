import { GraduationCap } from "lucide-react";
import type { Metadata } from "next";
import { cookies } from "next/headers";

import { PortalFrequencyCard } from "@/components/academic/portal-frequency";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import type { components } from "@/lib/api/schema";
import { selectedStudent, STUDENT_COOKIE, type PortalContext } from "@/lib/portal";
import { getTenantAccess, loadOrRedirect, requireModule } from "@/lib/server/session";

export const metadata: Metadata = { title: "Acadêmico" };

type Frequency = components["schemas"]["PortalFrequency"];

/** Frequência do aluno selecionado (T-404). Notas e boletim entram nas próximas entregas do C5. */
export default async function PortalAcademicPage() {
  const [access, context, jar] = await Promise.all([
    getTenantAccess(),
    loadOrRedirect<PortalContext>("portal/context/"),
    cookies(),
  ]);
  requireModule(access, "academic");
  const student = selectedStudent(context.students, jar.get(STUDENT_COOKIE)?.value);
  const items = student
    ? await loadOrRedirect<Frequency[]>(`academic/portal/students/${student.id}/frequency/`)
    : [];
  return (
    <>
      <PageHeader title="Acadêmico" {...(student ? { description: student.name } : {})} />
      {items.length === 0 ? (
        <EmptyState
          icon={GraduationCap}
          title="Nenhum período letivo em andamento"
          description="A frequência aparece aqui durante o ano letivo."
        />
      ) : (
        <div className="flex flex-col gap-4">
          {items.map((item) => (
            <PortalFrequencyCard key={item.enrollment_id} item={item} />
          ))}
        </div>
      )}
    </>
  );
}
