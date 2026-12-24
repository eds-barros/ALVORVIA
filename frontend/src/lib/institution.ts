/**
 * Rótulos e utilitários do núcleo da instituição (unidades, períodos, calendário e parâmetros).
 * Os valores seguem os `TextChoices` de `apps/institution/models.py`.
 */
import type { StatusLabel } from "@/lib/labels";

export const UNIT_KINDS = [
  { value: "school", label: "Escola" },
  { value: "campus", label: "Campus" },
  { value: "hub", label: "Polo EAD" },
  { value: "administrative", label: "Unidade administrativa" },
] as const;

export const EDUCATION_LEVELS = [
  { value: "basic", label: "Educação básica" },
  { value: "higher", label: "Educação superior" },
] as const;

export const PERIOD_KINDS = [
  { value: "annual", label: "Anual" },
  { value: "semester", label: "Semestral" },
  { value: "modular", label: "Modular" },
] as const;

export const EVENT_KINDS = [
  { value: "holiday", label: "Feriado" },
  { value: "recess", label: "Recesso" },
  { value: "non_school_day", label: "Dia não letivo" },
  { value: "extra_school_day", label: "Dia letivo extra" },
  { value: "event", label: "Evento" },
  { value: "deadline", label: "Prazo" },
] as const;

/** Tipos exibidos no calendário: os eventos e as provas, que têm cadastro próprio. */
export const EXAM_KIND = "exam";
export const CALENDAR_KINDS = [...EVENT_KINDS, { value: EXAM_KIND, label: "Prova" }] as const;

/** Dias da semana no padrão ISO (1 = segunda ... 7 = domingo). */
export const WEEKDAYS = [
  { value: 1, short: "Seg", label: "Segunda-feira" },
  { value: 2, short: "Ter", label: "Terça-feira" },
  { value: 3, short: "Qua", label: "Quarta-feira" },
  { value: 4, short: "Qui", label: "Quinta-feira" },
  { value: 5, short: "Sex", label: "Sexta-feira" },
  { value: 6, short: "Sáb", label: "Sábado" },
  { value: 7, short: "Dom", label: "Domingo" },
] as const;

const PERIOD_STATUS: Record<string, StatusLabel> = {
  planned: { label: "Planejado", tone: "info" },
  in_progress: { label: "Em andamento", tone: "success" },
  closed: { label: "Encerrado", tone: "neutral" },
};

const GRADING_STATUS: Record<string, StatusLabel> = {
  open: { label: "Aberta", tone: "success" },
  closed: { label: "Fechada", tone: "neutral" },
};

const ORIGIN: Record<string, StatusLabel> = {
  unit: { label: "Unidade", tone: "info" },
  institution: { label: "Instituição", tone: "success" },
  default: { label: "Padrão", tone: "neutral" },
};

function labelOf(options: ReadonlyArray<{ value: string; label: string }>, value: string): string {
  return options.find((o) => o.value === value)?.label ?? value;
}

function statusOf(table: Record<string, StatusLabel>, value: string): StatusLabel {
  return table[value] ?? { label: value, tone: "neutral" };
}

export const unitKindLabel = (value: string) => labelOf(UNIT_KINDS, value);
export const levelLabel = (value: string) => labelOf(EDUCATION_LEVELS, value);
export const periodKindLabel = (value: string) => labelOf(PERIOD_KINDS, value);
export const eventKindLabel = (value: string) => labelOf(CALENDAR_KINDS, value);
export const periodStatus = (value: string) => statusOf(PERIOD_STATUS, value);
export const gradingStatus = (value: string) => statusOf(GRADING_STATUS, value);
export const parameterOrigin = (value: string) => statusOf(ORIGIN, value);

export const PERIOD_STATUSES = Object.entries(PERIOD_STATUS).map(([value, l]) => ({
  value,
  label: l.label,
}));

/** Níveis ofertados pela unidade, em texto ("Educação básica e superior"). */
export function unitLevels(unit: { offers_basic: boolean; offers_higher: boolean }): string {
  if (unit.offers_basic && unit.offers_higher) return "Básica e superior";
  if (unit.offers_basic) return "Básica";
  if (unit.offers_higher) return "Superior";
  return "—";
}

export function weekdaysLabel(days: readonly number[]): string {
  return WEEKDAYS.filter((d) => days.includes(d.value))
    .map((d) => d.short)
    .join(", ");
}

/** Próximas transições de situação do período (RN-NUC-004: reabertura exige justificativa). */
export function periodTransitions(
  status: string,
  canReopen: boolean,
): Array<{ target: string; label: string; reopen: boolean }> {
  if (status === "planned")
    return [{ target: "in_progress", label: "Iniciar período", reopen: false }];
  if (status === "in_progress")
    return [{ target: "closed", label: "Encerrar período", reopen: false }];
  if (status === "closed" && canReopen)
    return [{ target: "in_progress", label: "Reabrir período", reopen: true }];
  return [];
}

export interface ParameterShape {
  type: string;
  nullable: boolean;
}

/** Valor de parâmetro para exibição (decimais chegam como texto; vazio = "não definido"). */
export function formatParameterValue(parameter: ParameterShape, value: unknown): string {
  if (value === null || value === undefined || value === "") return "Não definido";
  if (parameter.type === "bool") return value ? "Sim" : "Não";
  if (parameter.type === "decimal") return String(value).replace(".", ",");
  return String(value);
}

/**
 * Converte o texto digitado no tipo do parâmetro. Retorna `undefined` quando o texto não é
 * válido para o tipo (a API valida limites e formato).
 */
export function parseParameterInput(parameter: ParameterShape, raw: string): unknown {
  const text = raw.trim();
  if (text === "") return parameter.nullable ? null : undefined;
  if (parameter.type === "int") return /^-?\d+$/.test(text) ? Number(text) : undefined;
  if (parameter.type === "decimal") {
    const normalized = text.replace(",", ".");
    return /^-?\d+(\.\d+)?$/.test(normalized) ? normalized : undefined;
  }
  if (parameter.type === "bool") return text === "true";
  return text;
}
