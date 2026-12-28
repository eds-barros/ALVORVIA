import { CalendarSearch } from "lucide-react";
import type { Metadata } from "next";

import { PageHeader } from "@/components/layout/page-header";
import { WeekGrid } from "@/components/scheduling/week-grid";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterBar } from "@/components/ui/filter-bar";
import { Select } from "@/components/ui/select";
import type { components } from "@/lib/api/schema";
import { isUuid, pageQuery, param, type SearchParams } from "@/lib/server/params";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";
import { plural, TIMETABLES } from "@/lib/timetable";

export const metadata: Metadata = { title: "Horário por professor ou sala" };

/** Semana de um professor ou de uma sala, com os quadros publicados. */
export default async function WeekPage({ searchParams }: { searchParams: Promise<SearchParams> }) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requireModule(access, "academic");
  requirePermission(access, "scheduling.timetable.view");
  const id = (name: string) => {
    const value = param(params, name, 40);
    return isUuid(value) ? value : "";
  };
  const teacher = id("teacher_id");
  const room = teacher ? "" : id("room_id");
  const week = await loadOrRedirect<components["schemas"]["Week"]>(
    `scheduling/week/${pageQuery({ teacher_id: teacher, room_id: room }, 1)}`,
  );
  const chosen = teacher || room;
  return (
    <>
      <PageHeader
        title="Horário por professor ou sala"
        description="A semana conforme os quadros publicados."
        breadcrumbs={[
          { label: "Quadro de horários", href: TIMETABLES },
          { label: "Por professor ou sala" },
        ]}
      />
      <FilterBar clearHref={`${TIMETABLES}/consulta`}>
        <label className="flex flex-col gap-1 text-sm sm:w-72">
          <span className="font-medium">Professor</span>
          <Select name="teacher_id" defaultValue={teacher}>
            <option value="">Escolha</option>
            {week.teachers.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </Select>
        </label>
        <label className="flex flex-col gap-1 text-sm sm:w-56">
          <span className="font-medium">ou sala</span>
          <Select name="room_id" defaultValue={room}>
            <option value="">Escolha</option>
            {week.rooms.map((r) => (
              <option key={r.id} value={r.id}>
                {r.name}
              </option>
            ))}
          </Select>
        </label>
      </FilterBar>
      {week.lessons.length > 0 ? (
        <>
          <p className="text-text-muted mb-3 text-sm">
            {plural(week.lessons.length, "aula", "aulas")} por semana.
          </p>
          <WeekGrid
            lessons={week.lessons}
            show={teacher ? ["class", "room"] : ["class", "teacher"]}
          />
        </>
      ) : (
        <EmptyState
          icon={CalendarSearch}
          title={chosen ? "Nenhuma aula publicada" : "Escolha um professor ou uma sala"}
          description={
            chosen
              ? "Só entram os quadros publicados. Rascunho não aparece aqui."
              : "Se os dois forem escolhidos, vale o professor."
          }
        />
      )}
    </>
  );
}
