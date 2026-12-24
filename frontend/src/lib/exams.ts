/** Calendário de provas: tipos e textos da gestão e do portal. */
import type { components } from "@/lib/api/schema";
import { formatDate } from "@/lib/format";
import { EXAM_KIND, WEEKDAYS } from "@/lib/institution";

export type Exam = components["schemas"]["Exam"];
export type ExamClassOption = components["schemas"]["ExamClassOption"];
export type PortalExam = components["schemas"]["PortalExam"];

/** Item do calendário mensal: evento da instituição ou prova. */
export type CalendarItem = Omit<components["schemas"]["Event"], "kind"> & { kind: string };

const DAY_MS = 24 * 60 * 60 * 1000;

function dayNumber(iso: string): number {
  return Date.parse(`${iso}T00:00:00Z`) / DAY_MS;
}

export function weekdayName(iso: string): string {
  const day = new Date(`${iso}T00:00:00Z`).getUTCDay();
  return (WEEKDAYS[(day + 6) % 7]?.label ?? "").toLowerCase();
}

/** "Hoje", "Amanhã" ou a data, sempre com o dia da semana. */
export function examDay(iso: string, today: string): string {
  const full = `${weekdayName(iso)}, ${formatDate(iso)}`;
  const distance = dayNumber(iso) - dayNumber(today);
  if (distance === 0) return `Hoje, ${full}`;
  if (distance === 1) return `Amanhã, ${full}`;
  return full.charAt(0).toUpperCase() + full.slice(1);
}

export function examTime(time: string | null): string {
  return time ? `às ${time}` : "no horário da aula";
}

export function examTitle(exam: Pick<PortalExam, "subject_name" | "name" | "start_time">): string {
  return `${exam.subject_name}, ${exam.name}${exam.start_time ? ` ${examTime(exam.start_time)}` : ""}`;
}

export function examToCalendar(exam: Exam): CalendarItem {
  const place = exam.class_group_name ? `${exam.class_group_name}: ` : "";
  return {
    id: `exam-${exam.id}`,
    unit_id: exam.unit_id,
    academic_period_id: null,
    kind: EXAM_KIND,
    title: `${place}${exam.subject_name}`,
    description: [
      `${exam.name}, ${examTime(exam.start_time)}`,
      exam.content ? `Matéria: ${exam.content}` : "",
      exam.is_published ? "" : "Rascunho: ainda não aparece no portal.",
    ]
      .filter(Boolean)
      .join("\n"),
    start_date: exam.date,
    end_date: exam.date,
    suspends_classes: false,
    counts_as_school_day: false,
    is_public: exam.is_published,
  };
}

/** Turmas que têm prova, por nome, para o filtro. */
export function examClasses(exams: readonly Exam[]): { id: string; name: string }[] {
  const found = new Map<string, string>();
  for (const e of exams) if (e.class_group_id) found.set(e.class_group_id, e.class_group_name);
  return [...found]
    .map(([id, name]) => ({ id, name }))
    .sort((a, b) => a.name.localeCompare(b.name, "pt-BR", { numeric: true }));
}

/** Provas do próximo dia com prova (hoje conta). A lista chega em ordem de data. */
export function nextExams(exams: readonly PortalExam[], today: string): PortalExam[] {
  const first = exams.find((e) => e.date >= today);
  return first ? exams.filter((e) => e.date === first.date) : [];
}

/** Provas de cada dia, na ordem recebida. */
export function examsByDay(exams: readonly PortalExam[]): { date: string; exams: PortalExam[] }[] {
  const days: { date: string; exams: PortalExam[] }[] = [];
  for (const exam of exams) {
    const last = days.at(-1);
    if (last?.date === exam.date) last.exams.push(exam);
    else days.push({ date: exam.date, exams: [exam] });
  }
  return days;
}

export interface ExamBatch {
  name: string;
  is_published: boolean;
  items: { section_id: string; date: string; start_time: string | null; content: string }[];
}

/**
 * Corpo do cadastro em lote. Disciplina sem data fica de fora; hora ou matéria sem data é erro,
 * para não descartar em silêncio o que foi digitado.
 */
export function examBatch(data: FormData, option: ExamClassOption): ExamBatch | { error: string } {
  const text = (key: string) => String(data.get(key) ?? "").trim();
  const items: ExamBatch["items"] = [];
  for (const section of option.sections) {
    const date = text(`date-${section.id}`);
    const start_time = text(`time-${section.id}`) || null;
    const content = text(`content-${section.id}`);
    if (date) items.push({ section_id: section.id, date, start_time, content });
    else if (start_time || content) return { error: `Informe a data de ${section.subject_name}.` };
  }
  if (!text("name")) return { error: "Informe o nome da prova." };
  if (items.length === 0) return { error: "Informe a data de pelo menos uma disciplina." };
  return { name: text("name"), is_published: data.get("is_published") === "on", items };
}
