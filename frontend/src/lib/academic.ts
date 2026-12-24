import type { StatusTone } from "@/components/ui/status-badge";
import type { components } from "@/lib/api/schema";
import type { StatusLabel } from "@/lib/labels";

/** Diário de classe e frequência (HU-ACA-001, HU-ACA-006): rótulos e contas de exibição. */

type S = components["schemas"];
export type Lesson = S["Lesson"];
export type DiarySection = S["DiarySection"];
export type AttendanceStatus = S["AttendanceEntry"]["status"];

const ATTENDANCE: Record<string, { label: string; short: string }> = {
  present: { label: "presente", short: "P" },
  absent: { label: "falta", short: "F" },
  justified: { label: "falta justificada", short: "FJ" },
};

export const attendanceLabel = (value: string): string => ATTENDANCE[value]?.label ?? value;
export const attendanceShort = (value: string): string => ATTENDANCE[value]?.short ?? value;

const number = new Intl.NumberFormat("pt-BR", { maximumFractionDigits: 2 });

/** "2.00" → "2"; "1.50" → "1,5". */
export const formatHours = (value: string | number): string => number.format(Number(value));

export const formatPct = (value: string | null): string =>
  value === null ? "—" : `${number.format(Number(value))}%`;

/** Situação da aula em relação a hoje. */
export function lessonStatus(
  lesson: Pick<Lesson, "date" | "attendance_taken_at">,
  today: string,
): StatusLabel {
  if (lesson.attendance_taken_at) return { label: "Chamada feita", tone: "success" };
  if (lesson.date > today) return { label: "Planejada", tone: "neutral" };
  return { label: "Sem chamada", tone: "warning" };
}

export const sectionTitle = (s: Pick<DiarySection, "class_group_name" | "subject_name">): string =>
  s.class_group_name ? `${s.class_group_name} · ${s.subject_name}` : s.subject_name;

/** Quanto do limite de faltas já foi usado (RN-ACA-009), para o portal. */
export function absenceUsage(absent: string, limit: string): { pct: number; tone: StatusTone } {
  const max = Number(limit);
  const pct = max > 0 ? Math.round((Number(absent) / max) * 100) : 0;
  return { pct, tone: pct >= 80 ? "danger" : pct >= 50 ? "warning" : "success" };
}

/** Usuário só professor: a tela de início dele é "Hoje". */
export const isTeacherOnly = (roles: readonly string[]): boolean =>
  roles.length > 0 && roles.every((role) => role === "teacher");
