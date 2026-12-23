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

const DOCUMENT: Record<string, StatusLabel> = {
  missing: { label: "Não entregue", tone: "danger" },
  pending: { label: "Aguardando conferência", tone: "warning" },
  rejected: { label: "Rejeitado", tone: "danger" },
  expired: { label: "Vencido", tone: "danger" },
  verified: { label: "Conferido", tone: "success" },
  waived: { label: "Dispensado", tone: "info" },
};

const CONTRACT: Record<string, StatusLabel> = {
  queued: { label: "Na fila de envio", tone: "info" },
  sent: { label: "Aguardando assinatura", tone: "warning" },
  signed: { label: "Assinado", tone: "success" },
  refused: { label: "Recusado", tone: "danger" },
  expired: { label: "Expirado", tone: "danger" },
  failed: { label: "Falha no envio", tone: "danger" },
  cancelled: { label: "Cancelado", tone: "neutral" },
};

/** Situação de um documento exigido (RN-MAT-006). */
export const documentStatus = (value: string): StatusLabel =>
  DOCUMENT[value] ?? { label: value, tone: "neutral" };

/** Situação do contrato da matrícula (RF-MAT-006). */
export const contractStatus = (value: string): StatusLabel =>
  CONTRACT[value] ?? { label: value, tone: "neutral" };

/** Contrato que ocupa a matrícula: enquanto existir, não se gera outro. */
export const isCurrentContract = (status: string): boolean =>
  ["queued", "sent", "signed", "failed"].includes(status);

export const HOLDERS = [
  { value: "student", label: "Aluno" },
  { value: "financial_guardian", label: "Responsável financeiro" },
];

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
