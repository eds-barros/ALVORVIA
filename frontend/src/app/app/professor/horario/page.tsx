import { CalendarClock } from "lucide-react";
import type { Metadata } from "next";

import { PageHeader } from "@/components/layout/page-header";
import { WeekGrid } from "@/components/scheduling/week-grid";
import { EmptyState } from "@/components/ui/empty-state";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";
import type { WeekLesson } from "@/lib/timetable";

export const metadata: Metadata = { title: "Meu horário" };

/** Semana do professor, com os quadros publicados das suas turmas. */
export default async function TeacherWeekPage() {
  const access = await getTenantAccess();
  requireModule(access, "academic");
  requirePermission(access, "academic.diary.edit");
  const lessons = await loadOrRedirect<WeekLesson[]>("scheduling/my-week/");
  return (
    <>
      <PageHeader
        title="Meu horário"
        description="Suas aulas da semana."
        breadcrumbs={[{ label: "Hoje", href: "/app/professor" }, { label: "Meu horário" }]}
      />
      {lessons.length > 0 ? (
        <WeekGrid lessons={lessons} show={["class", "room"]} />
      ) : (
        <EmptyState
          icon={CalendarClock}
          title="Seu horário ainda não foi publicado"
          description="Ele aparece aqui quando a escola publicar o quadro das suas turmas."
        />
      )}
    </>
  );
}
