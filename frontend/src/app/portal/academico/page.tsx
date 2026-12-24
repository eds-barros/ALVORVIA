import { GraduationCap } from "lucide-react";
import type { Metadata } from "next";
import { cookies } from "next/headers";

import { PortalFrequencyCard } from "@/components/academic/portal-frequency";
import { PortalReportCard } from "@/components/academic/portal-report-card";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import type { ReportCard } from "@/lib/academic";
import type { components } from "@/lib/api/schema";
import { selectedStudent, STUDENT_COOKIE, type PortalContext } from "@/lib/portal";
import { getTenantAccess, loadOrRedirect, requireModule } from "@/lib/server/session";

export const metadata: Metadata = { title: "Acadêmico" };

type Frequency = components["schemas"]["PortalFrequency"];

/** Notas, boletim e frequência do aluno selecionado (T-403, T-404). */
export default async function PortalAcademicPage() {
  const [access, context, jar] = await Promise.all([
    getTenantAccess(),
    loadOrRedirect<PortalContext>("portal/context/"),
    cookies(),
  ]);
  requireModule(access, "academic");
  const student = selectedStudent(context.students, jar.get(STUDENT_COOKIE)?.value);
  const [items, cards] = student
    ? await Promise.all([
        loadOrRedirect<Frequency[]>(`academic/portal/students/${student.id}/frequency/`),
        loadOrRedirect<ReportCard[]>(`academic/portal/students/${student.id}/report-cards/`),
      ])
    : [[], []];
  return (
    <>
      <PageHeader title="Acadêmico" {...(student ? { description: student.name } : {})} />
      {items.length + cards.length === 0 ? (
        <EmptyState
          icon={GraduationCap}
          title="Nenhuma matrícula encontrada"
          description="As notas e a frequência aparecem aqui depois da matrícula."
        />
      ) : (
        <div className="flex flex-col gap-4">
          {cards.map((card) => (
            <PortalReportCard key={card.enrollment_id} card={card} studentId={student!.id} />
          ))}
          {items.map((item) => (
            <PortalFrequencyCard key={item.enrollment_id} item={item} />
          ))}
        </div>
      )}
    </>
  );
}
