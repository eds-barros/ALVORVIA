import { GraduationCap } from "lucide-react";
import type { Metadata } from "next";
import { cookies } from "next/headers";

import { PortalExams } from "@/components/academic/portal-exams";
import { PortalFrequencyCard } from "@/components/academic/portal-frequency";
import { PortalReportCard } from "@/components/academic/portal-report-card";
import { PageHeader } from "@/components/layout/page-header";
import { WeekGrid } from "@/components/scheduling/week-grid";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import type { ReportCard } from "@/lib/academic";
import type { components } from "@/lib/api/schema";
import type { PortalExam } from "@/lib/exams";
import { todayIso } from "@/lib/format";
import { selectedStudent, STUDENT_COOKIE, type PortalContext } from "@/lib/portal";
import { getTenantAccess, loadOrRedirect, requireModule } from "@/lib/server/session";
import type { PortalWeekLesson } from "@/lib/timetable";

export const metadata: Metadata = { title: "Acadêmico" };

type Frequency = components["schemas"]["PortalFrequency"];

/** Provas, notas, boletim e frequência do aluno selecionado (T-403, T-404). */
export default async function PortalAcademicPage() {
  const [access, context, jar] = await Promise.all([
    getTenantAccess(),
    loadOrRedirect<PortalContext>("portal/context/"),
    cookies(),
  ]);
  requireModule(access, "academic");
  const student = selectedStudent(context.students, jar.get(STUDENT_COOKIE)?.value);
  const [items, cards, exams, week] = student
    ? await Promise.all([
        loadOrRedirect<Frequency[]>(`academic/portal/students/${student.id}/frequency/`),
        loadOrRedirect<ReportCard[]>(`academic/portal/students/${student.id}/report-cards/`),
        loadOrRedirect<PortalExam[]>(`academic/portal/students/${student.id}/exams/`),
        loadOrRedirect<PortalWeekLesson[]>(`scheduling/portal/students/${student.id}/`),
      ])
    : [[], [], [], []];
  return (
    <>
      <PageHeader title="Acadêmico" {...(student ? { description: student.name } : {})} />
      {items.length + cards.length === 0 ? (
        <EmptyState
          icon={GraduationCap}
          title="Nenhuma matrícula encontrada"
          description="As provas, as notas e a frequência aparecem aqui depois da matrícula."
        />
      ) : (
        <div className="flex flex-col gap-4">
          <PortalExams exams={exams} today={todayIso()} />
          {week.length > 0 ? (
            <Card>
              <CardHeader>
                <CardTitle>Horário de aulas</CardTitle>
              </CardHeader>
              <CardContent>
                <WeekGrid lessons={week} show={["room"]} headingLevel="h3" />
              </CardContent>
            </Card>
          ) : null}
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
