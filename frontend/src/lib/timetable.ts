/** Quadro de horários: tipos e textos (RF-ACA-012, ADR-0056). */
import type { components } from "@/lib/api/schema";
import type { StatusLabel } from "@/lib/labels";
import { formatDate } from "@/lib/format";
import { WEEKDAYS } from "@/lib/institution";

type S = components["schemas"];
export type BellSchedule = S["BellSchedule"];
export type TimetableClass = S["TimetableClass"];
export type TimetableClassDetail = S["TimetableClassDetail"];
export type TimetableDetail = S["TimetableDetail"];
export type TimetableVersion = S["TimetableVersion"];
export type TimetableConflict = S["TimetableConflict"];
export type WeekLesson = S["WeekLesson"];
export type PortalWeekLesson = S["PortalWeekLesson"];

export const TIMETABLES = "/app/academico/horarios";

export const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

export function weekdayLabel(weekday: number): string {
  return WEEKDAYS[weekday - 1]?.label ?? "";
}

/** Situação do quadro na lista de turmas; conflito e rascunho aparecem à parte. */
export function classStatus(item: TimetableClass): StatusLabel {
  if (item.current_from)
    return { label: `Em vigor desde ${formatDate(item.current_from)}`, tone: "success" };
  if (item.next_from) return { label: `Começa em ${formatDate(item.next_from)}`, tone: "info" };
  return { label: "Sem quadro publicado", tone: "neutral" };
}

export function versionLabel(version: TimetableVersion): string {
  const from = formatDate(version.valid_from);
  if (version.status === "draft") return `Rascunho, a partir de ${from}`;
  if (version.status === "replaced") return `Substituído, de ${from}`;
  if (version.is_current) return `Em vigor desde ${from}`;
  return version.valid_until
    ? `De ${from} a ${formatDate(version.valid_until)}`
    : `A partir de ${from}`;
}

/** Versão aberta ao entrar: a pedida, o rascunho, a que está em vigor ou a mais recente. */
export function pickVersion(
  versions: readonly TimetableVersion[],
  wanted: string,
): TimetableVersion | undefined {
  return (
    versions.find((v) => v.id === wanted) ??
    versions.find((v) => v.status === "draft") ??
    versions.find((v) => v.is_current) ??
    versions[0]
  );
}

export function conflictText(c: TimetableConflict): string {
  const who = c.kind === "teacher" ? c.resource_name : `A sala ${c.resource_name}`;
  const verb = c.kind === "teacher" ? "já dá aula para" : "já recebe";
  return `${weekdayLabel(c.weekday)}, ${c.start_time}: ${who} ${verb} ${c.other_class} das ${c.other_start_time} às ${c.other_end_time}.`;
}

/** Aulas de cada dia que tem aula, na ordem de início. */
export function lessonsByDay<T extends { weekday: number; start_time: string }>(
  lessons: readonly T[],
): { weekday: number; lessons: T[] }[] {
  return WEEKDAYS.map((d) => ({
    weekday: d.value,
    lessons: lessons
      .filter((x) => x.weekday === d.value)
      .sort((a, b) => a.start_time.localeCompare(b.start_time)),
  })).filter((d) => d.lessons.length > 0);
}

/** Aulas por semana de cada disciplina, para conferir com a matriz. */
export function weeklyCount(
  sections: TimetableClassDetail["sections"],
  entries: TimetableDetail["entries"],
): { id: string; name: string; teachers: string; total: number }[] {
  return sections.map((s) => ({
    id: s.id,
    name: s.subject_name,
    teachers: s.teacher_names.join(", "),
    total: entries.filter((e) => e.section_id === s.id).length,
  }));
}
