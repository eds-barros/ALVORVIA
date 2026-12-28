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

export const PENDING_DOCUMENTS = "/app/matriculas/documentos";

/** Situações que ainda pedem ação da família ou da Secretaria, na ordem da tela. */
export const OPEN_DOCUMENT_STATUSES = ["pending", "missing", "rejected", "expired"] as const;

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

const PRE_ENROLLMENT: Record<string, StatusLabel> = {
  draft: { label: "Rascunho", tone: "neutral" },
  submitted: { label: "Em análise", tone: "warning" },
  rejected: { label: "Recusada", tone: "danger" },
  converted: { label: "Convertida em matrícula", tone: "success" },
};

/** Situação da pré-matrícula online (RF-MAT-004). */
export const preEnrollmentStatus = (value: string): StatusLabel =>
  PRE_ENROLLMENT[value] ?? { label: value, tone: "neutral" };

/** Situações que a Secretaria vê: rascunho é só do responsável. */
export const PRE_ENROLLMENT_STATUSES = Object.entries(PRE_ENROLLMENT)
  .filter(([value]) => value !== "draft")
  .map(([value, l]) => ({ value, label: l.label }));

export const RELATIONSHIPS: Record<string, string> = {
  mother: "Mãe",
  father: "Pai",
  legal_guardian: "Tutor(a) legal",
  grandparent: "Avó/Avô",
  sibling: "Irmã(o)",
  stepparent: "Madrasta/Padrasto",
  other: "Outro",
};

export const HOLDER_SHORT: Record<string, string> = {
  student: "aluno",
  financial_guardian: "responsável",
};

export const SHIFTS: Record<string, string> = {
  morning: "Manhã",
  afternoon: "Tarde",
  evening: "Noite",
  full_day: "Integral",
};

const CAMPAIGN: Record<string, StatusLabel> = {
  scheduled: { label: "Agendada", tone: "info" },
  open: { label: "Aberta", tone: "success" },
  closed: { label: "Encerrada", tone: "neutral" },
};

export const campaignState = (value: string): StatusLabel =>
  CAMPAIGN[value] ?? { label: value, tone: "neutral" };

const SITUATION: Record<string, StatusLabel> = {
  not_started: { label: "Não iniciou", tone: "warning" },
  requested: { label: "Pedida", tone: "info" },
  confirmed: { label: "Efetivada", tone: "success" },
  blocked_debt: { label: "Bloqueada por débito", tone: "danger" },
  no_class: { label: "Sem turma da série seguinte", tone: "neutral" },
};

/** Situação do aluno na campanha de rematrícula (RF-MAT-007). */
export const renewalSituation = (value: string): StatusLabel =>
  SITUATION[value] ?? { label: value, tone: "neutral" };

export const SITUATIONS = Object.entries(SITUATION).map(([value, l]) => ({
  value,
  label: l.label,
}));

export const MOVEMENT_KINDS: Record<string, string> = {
  internal_transfer: "Transferência interna",
  external_transfer: "Transferência para outra escola",
  lock: "Trancamento",
  return: "Reingresso",
  cancel: "Cancelamento",
};

const MOVEMENT: Record<string, StatusLabel> = {
  scheduled: { label: "Agendada", tone: "info" },
  applied: { label: "Efetivada", tone: "success" },
  withdrawn: { label: "Desfeita", tone: "neutral" },
};

export const movementKind = (value: string): string => MOVEMENT_KINDS[value] ?? value;

/** Situação da movimentação (RF-MAT-009, RF-MAT-010). */
export const movementStatus = (value: string): StatusLabel =>
  MOVEMENT[value] ?? { label: value, tone: "neutral" };

export const MOVEMENT_STATUSES = Object.entries(MOVEMENT).map(([value, l]) => ({
  value,
  label: l.label,
}));

/** Origem e destino em uma linha; a unidade só aparece quando muda. */
export function movementRoute(m: {
  unit_name: string;
  class_group_name: string;
  to_unit_name: string;
  to_class_group_name: string;
  destination_school: string;
}): string {
  if (m.to_class_group_name) {
    const moved = m.to_unit_name !== m.unit_name;
    const from = moved ? `${m.class_group_name} (${m.unit_name})` : m.class_group_name;
    const to = moved ? `${m.to_class_group_name} (${m.to_unit_name})` : m.to_class_group_name;
    return `${from} → ${to}`;
  }
  return m.destination_school
    ? `${m.class_group_name} → ${m.destination_school}`
    : m.class_group_name;
}
