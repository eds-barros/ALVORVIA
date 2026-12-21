import type { StatusLabel } from "@/lib/labels";

/** Matrícula (HU-MAT-002): rótulos e regras de exibição. */

const STATUS: Record<string, StatusLabel> = {
  pending: { label: "Pendente", tone: "warning" },
  active: { label: "Ativa", tone: "success" },
  locked: { label: "Trancada", tone: "info" },
  cancelled: { label: "Cancelada", tone: "neutral" },
  transferred: { label: "Transferida", tone: "neutral" },
  completed: { label: "Concluída", tone: "success" },
};

const KIND: Record<string, string> = { new: "Matrícula", re_enrollment: "Rematrícula" };

export const enrollmentStatus = (value: string): StatusLabel =>
  STATUS[value] ?? { label: value, tone: "neutral" };

export const enrollmentKind = (value: string): string => KIND[value] ?? value;

export const ENROLLMENT_STATUSES = Object.entries(STATUS).map(([value, l]) => ({
  value,
  label: l.label,
}));

export interface Occupancy {
  capacity: number;
  taken: number;
  available: number;
}

/** Texto e tom da ocupação de uma turma (RN-MAT-001). */
export function occupancyLabel(o: Occupancy): StatusLabel {
  if (o.available === 0) return { label: `Lotada (${o.taken}/${o.capacity})`, tone: "danger" };
  if (o.available <= Math.max(1, Math.floor(o.capacity * 0.1)))
    return { label: `${o.available} vaga(s) restante(s)`, tone: "warning" };
  return { label: `${o.available} de ${o.capacity} vagas livres`, tone: "success" };
}
