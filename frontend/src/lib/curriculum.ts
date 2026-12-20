/**
 * Rótulos e utilitários da estrutura acadêmica (cursos, matrizes, disciplinas e salas).
 * Os valores seguem os `TextChoices` de `apps/curriculum/models.py`.
 */
import type { StatusLabel } from "@/lib/labels";

type Option = { value: string; label: string };

export const STAGES = [
  { value: "early_childhood", label: "Educação Infantil" },
  { value: "elementary_early", label: "Ensino Fundamental — Anos Iniciais" },
  { value: "elementary_late", label: "Ensino Fundamental — Anos Finais" },
  { value: "high_school", label: "Ensino Médio" },
] as const;

export const DEGREE_TYPES = [
  { value: "bachelor", label: "Bacharelado" },
  { value: "licentiate", label: "Licenciatura" },
  { value: "technologist", label: "Tecnólogo" },
  { value: "specialization", label: "Especialização (lato sensu)" },
  { value: "master", label: "Mestrado" },
  { value: "doctorate", label: "Doutorado" },
  { value: "extension", label: "Extensão" },
] as const;

export const MODALITIES = [
  { value: "in_person", label: "Presencial" },
  { value: "distance", label: "A distância" },
  { value: "hybrid", label: "Híbrido" },
] as const;

export const COMPONENT_KINDS = [
  { value: "mandatory", label: "Obrigatória" },
  { value: "elective", label: "Eletiva" },
  { value: "optional", label: "Optativa" },
] as const;

export const ASSESSMENT_TYPES = [
  { value: "numeric", label: "Nota numérica" },
  { value: "concept", label: "Conceito" },
  { value: "descriptive", label: "Parecer descritivo" },
  { value: "none", label: "Sem avaliação" },
] as const;

export const REQUISITE_KINDS = [
  { value: "prerequisite", label: "Pré-requisito" },
  { value: "corequisite", label: "Correquisito" },
] as const;

export const ROOM_KINDS = [
  { value: "classroom", label: "Sala de aula" },
  { value: "lab", label: "Laboratório" },
  { value: "auditorium", label: "Auditório" },
  { value: "sports", label: "Espaço esportivo" },
  { value: "other", label: "Outro" },
] as const;

const CURRICULUM_STATUS: Record<string, StatusLabel> = {
  draft: { label: "Rascunho", tone: "warning" },
  active: { label: "Vigente", tone: "success" },
  retired: { label: "Descontinuada", tone: "neutral" },
};

function labelOf(options: readonly Option[], value: string): string {
  return options.find((o) => o.value === value)?.label ?? value;
}

export const stageLabel = (value: string) => labelOf(STAGES, value);
export const degreeLabel = (value: string) => labelOf(DEGREE_TYPES, value);
export const modalityLabel = (value: string) => labelOf(MODALITIES, value);
export const componentKindLabel = (value: string) => labelOf(COMPONENT_KINDS, value);
export const assessmentLabel = (value: string) => labelOf(ASSESSMENT_TYPES, value);
export const requisiteKindLabel = (value: string) => labelOf(REQUISITE_KINDS, value);
export const roomKindLabel = (value: string) => labelOf(ROOM_KINDS, value);
export const curriculumStatus = (value: string): StatusLabel =>
  CURRICULUM_STATUS[value] ?? { label: value, tone: "neutral" };

/** Etapa (básica) ou grau (superior) do curso. */
export function programKindLabel(program: {
  education_level: string;
  stage: string;
  degree_type: string;
}): string {
  return program.education_level === "basic"
    ? stageLabel(program.stage)
    : degreeLabel(program.degree_type);
}

function decimalText(value: string): string {
  return Number(value).toLocaleString("pt-BR", { maximumFractionDigits: 2 });
}

/** Horas decimais da API ("160.00") em texto ("160 h"; "12,5 h"). */
export function formatHours(value: string | null | undefined): string {
  if (value === null || value === undefined || value === "") return "—";
  return `${decimalText(value)} h`;
}

/** Créditos decimais ("4.00" → "4"). */
export function formatCredits(value: string | null | undefined): string {
  if (value === null || value === undefined || value === "") return "—";
  return decimalText(value);
}

/** Texto livre separado por vírgulas → lista sem vazios nem repetições. */
export function parseList(raw: string): string[] {
  return [
    ...new Set(
      raw
        .split(",")
        .map((item) => item.trim())
        .filter(Boolean),
    ),
  ];
}

/** Número opcional de um campo de formulário (vazio → null). */
export function optionalNumber(raw: FormDataEntryValue | null): number | null {
  const text = String(raw ?? "").trim();
  return text === "" ? null : Number(text);
}

/** Decimal opcional como texto para a API ("12,5" → "12.5"; vazio → null). */
export function optionalDecimal(raw: FormDataEntryValue | null): string | null {
  const text = String(raw ?? "")
    .trim()
    .replace(",", ".");
  return text === "" ? null : text;
}

// ------------------------------------------------------------------ turmas e ofertas (C2.2)

export const SHIFTS = [
  { value: "morning", label: "Manhã" },
  { value: "afternoon", label: "Tarde" },
  { value: "evening", label: "Noite" },
  { value: "full_day", label: "Integral" },
] as const;

export const TEACHING_ROLES = [
  { value: "lead", label: "Titular" },
  { value: "assistant", label: "Auxiliar" },
  { value: "substitute", label: "Substituto" },
] as const;

const OFFER_STATUS: Record<string, StatusLabel> = {
  planned: { label: "Planejada", tone: "warning" },
  open: { label: "Aberta", tone: "success" },
  closed: { label: "Encerrada", tone: "neutral" },
  cancelled: { label: "Cancelada", tone: "danger" },
};

export const shiftLabel = (value: string) => labelOf(SHIFTS, value);
export const teachingRoleLabel = (value: string) => labelOf(TEACHING_ROLES, value);
/** Situação de turma ou turma-disciplina. */
export const offerStatus = (value: string): StatusLabel =>
  OFFER_STATUS[value] ?? { label: value, tone: "neutral" };

/** Data ISO ("2026-03-01") em dd/mm/aaaa; vazio → "em aberto". */
export function formatDate(value: string | null | undefined): string {
  if (!value) return "em aberto";
  const [year, month, day] = value.split("-");
  return `${day}/${month}/${year}`;
}
