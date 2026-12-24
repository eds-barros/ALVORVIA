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

// --------------------------------------------------------------------------- notas e fechamento

export type GradeSheet = S["GradeSheet"];
export type Scheme = S["SchemeWrite"];

/** Dispensado: a avaliação sai da conta do aluno. */
export const EXEMPT = "D";

export const formatGrade = (value: string | null): string =>
  value === null ? "—" : number.format(Number(value));

/** Texto da célula: nota com vírgula, `D` ou vazio. */
export const gradeText = (score?: { value: string | null; is_exempt: boolean }): string =>
  !score ? "" : score.is_exempt ? EXEMPT : score.value === null ? "" : formatGrade(score.value);

/** Lê a célula; `null` quando o texto não é nota válida para a avaliação. */
export function parseGrade(
  text: string,
  max: string,
): { value: string | null; is_exempt: boolean } | null {
  const raw = text.trim();
  if (!raw) return { value: null, is_exempt: false };
  if (raw.toUpperCase() === EXEMPT) return { value: null, is_exempt: true };
  if (!/^\d{1,4}([.,]\d{1,2})?$/.test(raw)) return null;
  const value = raw.replace(",", ".");
  return Number(value) <= Number(max) ? { value, is_exempt: false } : null;
}

const CLOSURE: Record<string, StatusLabel> = {
  open: { label: "Em aberto", tone: "neutral" },
  closed: { label: "Fechado", tone: "success" },
  reopened: { label: "Reaberto", tone: "warning" },
};
export const closureStatus = (value: string): StatusLabel =>
  CLOSURE[value] ?? { label: value, tone: "neutral" };

type Options<T extends string> = readonly { value: T; label: string }[];

export const SCHEME_KINDS: Options<Scheme["kind"]> = [
  { value: "numeric", label: "Nota" },
  { value: "concept", label: "Conceito" },
  { value: "descriptive", label: "Parecer descritivo" },
];
export const ROUNDINGS: Options<Scheme["rounding"]> = [
  { value: "half_up", label: "Mais próximo (metade sobe)" },
  { value: "truncate", label: "Sem arredondar (corta as casas)" },
  { value: "half_step", label: "De meio em meio ponto" },
];
export const FORMULAS: Options<Scheme["stage_formula"]> = [
  { value: "weighted", label: "Média ponderada" },
  { value: "arithmetic", label: "Média simples" },
  { value: "sum", label: "Soma dos pontos" },
];
export const RECOVERIES: Options<Scheme["recovery_policy"]> = [
  { value: "none", label: "Sem recuperação na etapa" },
  { value: "replace_if_higher", label: "Substitui a média se for maior" },
  { value: "average", label: "Faz média com a nota da etapa" },
  { value: "replace", label: "Sempre substitui a média" },
];
export const optionLabel = (options: Options<string>, value: string): string =>
  options.find((o) => o.value === value)?.label ?? value;
export const FINAL_RECOVERIES: Options<Scheme["recovery_policy"]> = [
  { value: "none", label: "Sem recuperação final" },
  { value: "replace_if_higher", label: "Substitui a média do ano se for maior" },
  { value: "average", label: "Faz média com a média do ano" },
  { value: "replace", label: "Sempre substitui a média do ano" },
];

// --------------------------------------------------------------------------- resultado final

export const RESULTS_LIST = "/app/academico/resultados";

export type ClassResult = S["ClassResult"];
export type StudentResult = S["StudentResult"];
export type ExamSheet = S["ExamSheet"];
export type Transcript = S["Transcript"];
export type ReportCard = S["PortalReportCard"];
export type Outcome = S["StudentOutcomeEnum"];

const OUTCOME: Record<Outcome, StatusLabel> = {
  approved: { label: "Aprovado", tone: "success" },
  approved_by_council: { label: "Aprovado pelo conselho", tone: "success" },
  completed: { label: "Concluiu o período", tone: "success" },
  in_recovery: { label: "Em recuperação final", tone: "warning" },
  failed_grade: { label: "Reprovado por nota", tone: "danger" },
  failed_attendance: { label: "Reprovado por frequência", tone: "danger" },
  missing: { label: "Sem notas suficientes", tone: "warning" },
};
export const outcomeStatus = (value: Outcome): StatusLabel => OUTCOME[value];

const RESULT: Record<string, StatusLabel> = {
  open: { label: "Não apurado", tone: "neutral" },
  computed: { label: "Apurado", tone: "info" },
  published: { label: "Publicado", tone: "success" },
};
export const resultStatus = (value: string): StatusLabel =>
  RESULT[value] ?? { label: value, tone: "neutral" };

const grade = new Intl.NumberFormat("pt-BR", {
  minimumFractionDigits: 1,
  maximumFractionDigits: 2,
});
/** Como no boletim: ao menos uma casa ("8,0"). */
export const formatFinal = (value: string | null): string =>
  value === null ? "—" : grade.format(Number(value));
