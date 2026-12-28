import Link from "next/link";

import type { WeekLesson } from "@/lib/timetable";

/** Horário de hoje do professor, com o caminho para o diário de cada turma. */
export function TodayLessons({ lessons }: { lessons: readonly WeekLesson[] }) {
  if (lessons.length === 0) return null;
  const today = lessons.filter((x) => x.is_today);
  return (
    <section aria-labelledby="schedule-title" className="flex flex-col gap-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="schedule-title" className="text-lg font-semibold">
          Seu horário de hoje
        </h2>
        <Link
          href="/app/professor/horario"
          className="text-link text-sm font-medium underline-offset-4 hover:underline"
        >
          Ver a semana
        </Link>
      </div>
      {today.length === 0 ? (
        <p className="text-text-muted text-sm">Nenhuma aula no quadro para hoje.</p>
      ) : (
        <ol className="border-border bg-surface divide-border divide-y rounded-md border">
          {today.map((x) => (
            <li
              key={x.id}
              className="flex flex-wrap items-baseline gap-x-4 gap-y-1 px-4 py-3 text-sm"
            >
              <span className="text-text-muted tabular-nums">
                {x.start_time} às {x.end_time}
              </span>
              <Link
                href={`/app/professor/turmas/${x.section_id}`}
                className="text-link font-medium underline-offset-4 hover:underline"
              >
                {x.subject_name}, {x.class_group_name}
              </Link>
              {x.room_name ? <span className="text-text-muted">{x.room_name}</span> : null}
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
