import { StatusBadge } from "@/components/ui/status-badge";
import { formatDate } from "@/lib/format";
import {
  lessonsByDay,
  weekdayLabel,
  type PortalWeekLesson,
  type WeekLesson,
} from "@/lib/timetable";
import { cn } from "@/lib/utils";

type AnyLesson = PortalWeekLesson & Partial<WeekLesson>;

/** Semana de leitura: um bloco por dia, lado a lado no computador e empilhado no celular. */
export function WeekGrid({
  lessons,
  show,
  headingLevel: Heading = "h2",
}: {
  lessons: readonly AnyLesson[];
  /** O que identifica a aula além da disciplina. */
  show: readonly ("class" | "teacher" | "room")[];
  headingLevel?: "h2" | "h3";
}) {
  const days = lessonsByDay(lessons);
  // Quadro que ainda não começou: a data aparece uma vez, ou em cada aula quando as turmas diferem.
  const starts = new Set(lessons.map((x) => x.starts_on));
  const [common] = starts.size === 1 ? starts : [null];
  return (
    <div className="flex flex-col gap-3">
      {common ? (
        <StatusBadge tone="info" className="self-start">
          {`Vale a partir de ${formatDate(common)}`}
        </StatusBadge>
      ) : null}
      <div
        className={cn(
          "grid gap-4 sm:grid-cols-2",
          days.length > 5 ? "xl:grid-cols-6" : "xl:grid-cols-5",
        )}
      >
        {days.map((day) => (
          <section key={day.weekday} className="border-border bg-surface rounded-md border p-4">
            <Heading className="mb-2 text-sm font-bold">{weekdayLabel(day.weekday)}</Heading>
            <ul className="divide-border divide-y text-sm">
              {day.lessons.map((x) => {
                const details = [
                  show.includes("class") && x.class_group_name,
                  show.includes("teacher") && x.teacher_names?.join(", "),
                  show.includes("room") && x.room_name,
                ].filter(Boolean);
                return (
                  <li
                    key={x.id}
                    className="flex gap-3 py-2 first:pt-0 last:pb-0 xl:flex-col xl:gap-0.5"
                  >
                    <span className="text-text-muted shrink-0 tabular-nums">
                      {x.start_time} às {x.end_time}
                    </span>
                    <span className="flex flex-col gap-0.5">
                      <span className="font-medium">{x.subject_name}</span>
                      {details.length > 0 ? (
                        <span className="text-text-muted">{details.join(", ")}</span>
                      ) : null}
                      {x.starts_on && !common ? (
                        <StatusBadge tone="info" className="self-start">
                          {`A partir de ${formatDate(x.starts_on)}`}
                        </StatusBadge>
                      ) : null}
                    </span>
                  </li>
                );
              })}
            </ul>
          </section>
        ))}
      </div>
    </div>
  );
}
