import { CalendarDays } from "lucide-react";
import type { Metadata } from "next";

import { LessonList, SectionCards, TEACHER_AREA } from "@/components/academic/diary";
import { PageHeader } from "@/components/layout/page-header";
import { TodayLessons } from "@/components/scheduling/today-lessons";
import { EmptyState } from "@/components/ui/empty-state";
import type { components } from "@/lib/api/schema";
import { formatDate } from "@/lib/format";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";
import type { WeekLesson } from "@/lib/timetable";

export const metadata: Metadata = { title: "Hoje" };

/** Aulas de hoje, aulas passadas sem chamada e as turmas do professor (T-301). */
export default async function TeacherTodayPage() {
  const access = await getTenantAccess();
  requireModule(access, "academic");
  requirePermission(access, "academic.diary.edit");
  const [day, week] = await Promise.all([
    loadOrRedirect<components["schemas"]["Today"]>("academic/today/"),
    loadOrRedirect<WeekLesson[]>("scheduling/my-week/"),
  ]);
  return (
    <>
      <PageHeader title={`Hoje · ${formatDate(day.date)}`} description="Suas aulas e pendências." />
      <div className="flex flex-col gap-8">
        <TodayLessons lessons={week} />
        {day.pending.length > 0 ? (
          <section aria-labelledby="pending-title" className="flex flex-col gap-3">
            <h2 id="pending-title" className="text-lg font-semibold">
              Aulas sem chamada
            </h2>
            <LessonList
              lessons={day.pending}
              sections={day.sections}
              today={day.date}
              area={TEACHER_AREA}
              label="Aulas sem chamada"
            />
          </section>
        ) : null}
        {day.lessons.length > 0 ? (
          <section aria-labelledby="today-title" className="flex flex-col gap-3">
            <h2 id="today-title" className="text-lg font-semibold">
              Aulas de hoje
            </h2>
            <LessonList
              lessons={day.lessons}
              sections={day.sections}
              today={day.date}
              area={TEACHER_AREA}
              label="Aulas de hoje"
            />
          </section>
        ) : null}
        <section aria-labelledby="sections-title" className="flex flex-col gap-3">
          <h2 id="sections-title" className="text-lg font-semibold">
            Registrar aula
          </h2>
          {day.sections.length === 0 ? (
            <EmptyState
              icon={CalendarDays}
              title="Nenhuma turma atribuída a você hoje"
              description="A Secretaria aloca os professores nas turmas. Se falta alguma, fale com ela."
            />
          ) : (
            <SectionCards sections={day.sections} today={day.date} />
          )}
        </section>
      </div>
    </>
  );
}
