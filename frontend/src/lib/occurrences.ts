import type { StatusTone } from "@/components/ui/status-badge";
import type { components } from "@/lib/api/schema";
import { formatDate } from "@/lib/format";

/** Ocorrências pedagógicas e disciplinares (RF-EAD-002, ADR-0054). */
type S = components["schemas"];
export type Occurrence = S["Occurrence"];
export type OccurrenceDetail = S["OccurrenceDetail"];
export type OccurrencePage = S["OccurrencePage"];
export type OccurrenceType = S["OccurrenceType"];
export type OccurrenceStudent = S["OccurrenceStudent"];
export type OccurrenceSummary = S["OccurrenceSummary"];
export type PortalOccurrence = S["PortalOccurrence"];
type Severity = OccurrenceType["severity"];
type Measure = PortalOccurrence["measure"];

export const OCCURRENCES = "/app/ocorrencias";
export const OCCURRENCE_TYPES = `${OCCURRENCES}/tipos`;
export const TEACHER_OCCURRENCES = "/app/professor/ocorrencias";
export const PORTAL_OCCURRENCES = "/portal/ocorrencias";
export const REGISTER_OCCURRENCE = "pedagogical.occurrence.register";
export const MANAGE_OCCURRENCES = "pedagogical.occurrence.manage";

export const SEVERITIES: readonly { value: Severity; label: string }[] = [
  { value: "light", label: "Leve" },
  { value: "medium", label: "Média" },
  { value: "serious", label: "Grave" },
];
export const severityLabel = (value: Severity) =>
  SEVERITIES.find((s) => s.value === value)?.label ?? value;

/** As medidas possíveis e quem pode aplicá-las dependem do regimento da escola (A VALIDAR). */
export const MEASURES: readonly { value: Measure; label: string }[] = [
  { value: "none", label: "Nenhuma, só informar a família" },
  { value: "verbal_warning", label: "Advertência verbal" },
  { value: "written_warning", label: "Advertência por escrito" },
  { value: "meeting", label: "Convocação para reunião" },
  { value: "referral", label: "Encaminhamento à Orientação" },
  { value: "suspension", label: "Suspensão" },
];

export function measureText(
  item: Pick<PortalOccurrence, "suspension_start" | "suspension_end"> & { measure: string },
): string {
  if (!item.measure || item.measure === "none") return "Nenhuma";
  const label = MEASURES.find((m) => m.value === item.measure)?.label ?? item.measure;
  if (item.measure !== "suspension") return label;
  return item.suspension_start === item.suspension_end
    ? `${label} em ${formatDate(item.suspension_start)}`
    : `${label} de ${formatDate(item.suspension_start)} a ${formatDate(item.suspension_end)}`;
}

export const OCCURRENCE_FILTERS: readonly { value: string; label: string }[] = [
  { value: "open", label: "Em análise" },
  { value: "awaiting", label: "Aguardando ciência" },
  { value: "late", label: "Ciência atrasada" },
  { value: "published", label: "Comunicadas" },
  { value: "dismissed", label: "Arquivadas" },
  { value: "cancelled", label: "Canceladas" },
];

type StatusFields = Pick<
  Occurrence,
  "status" | "requires_acknowledgement" | "acknowledged" | "is_late"
>;

/** A situação que importa para quem acompanha: comunicada só termina com a ciência. */
export function occurrenceStatus(item: StatusFields): { label: string; tone: StatusTone } {
  if (item.status === "open") return { label: "Em análise", tone: "info" };
  if (item.status === "dismissed") return { label: "Arquivada", tone: "neutral" };
  if (item.status === "cancelled") return { label: "Cancelada", tone: "neutral" };
  if (!item.requires_acknowledgement) return { label: "Comunicada", tone: "success" };
  if (item.acknowledged) return { label: "Família ciente", tone: "success" };
  return item.is_late
    ? { label: "Ciência atrasada", tone: "danger" }
    : { label: "Aguardando ciência", tone: "warning" };
}
