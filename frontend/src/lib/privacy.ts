import type { StatusTone } from "@/components/ui/status-badge";
import type { components } from "@/lib/api/schema";

/** Privacidade: pedidos dos titulares e consentimentos (HU-POR-004, HU-CAD-008). */
type Schemas = components["schemas"];
export type RequestRow = Schemas["RequestRow"];
export type RequestDetail = Schemas["RequestDetail"];
export type RequestPage = Schemas["PrivacyRequestPage"];
export type RequestKind = RequestRow["kind"];
export type ConsentTerm = Schemas["Term"];
export type ConsentPage = Schemas["ConsentPage"];
export type PortalPrivacy = Schemas["PortalPrivacy"];
export type PortalRequest = Schemas["PortalRequest"];
export type PortalConsent = Schemas["PortalConsent"];

export const PRIVACY = "/app/privacidade";
export const TERMS = `${PRIVACY}/termos`;
export const PORTAL_PRIVACY = "/portal/privacidade";
export const MANAGE_REQUESTS = "privacy.request.manage";
export const MANAGE_CONSENTS = "privacy.consent.manage";

export const REQUEST_KINDS: readonly { value: RequestKind; label: string; hint: string }[] = [
  {
    value: "access",
    label: "Receber uma cópia dos dados",
    hint: "Você recebe um PDF com os dados que a escola guarda.",
  },
  {
    value: "correction",
    label: "Corrigir um dado",
    hint: "Diga qual dado está errado e qual é o certo.",
  },
  {
    value: "portability",
    label: "Levar os dados para outra escola",
    hint: "Além do PDF, você recebe um arquivo que outros sistemas conseguem ler.",
  },
  {
    value: "erasure",
    label: "Eliminar os dados",
    hint: "A escola analisa o pedido antes. A eliminação não pode ser desfeita.",
  },
  {
    value: "information",
    label: "Saber como os dados são usados",
    hint: "Escreva a sua dúvida.",
  },
];

const KIND_LABELS: Record<RequestKind, string> = {
  access: "Acesso aos dados",
  correction: "Correção",
  portability: "Portabilidade",
  erasure: "Eliminação",
  information: "Informação",
};
export const kindLabel = (kind: RequestKind) => KIND_LABELS[kind];

/** Pedidos que não se entendem sem explicação. */
export const needsDetails = (kind: RequestKind) => kind === "correction" || kind === "information";
/** Pedidos respondidos com os arquivos do titular. */
export const hasReport = (kind: RequestKind) => kind === "access" || kind === "portability";

const STATUS: Record<RequestRow["status"], { label: string; tone: StatusTone }> = {
  open: { label: "Aberto", tone: "info" },
  in_progress: { label: "Em atendimento", tone: "warning" },
  answered: { label: "Atendido", tone: "success" },
  rejected: { label: "Recusado", tone: "neutral" },
};
export const requestStatus = (status: RequestRow["status"]) => STATUS[status];
export const isRunning = (status: RequestRow["status"]) =>
  status === "open" || status === "in_progress";

const BLOCKERS: Record<string, string> = {
  active_student: "É aluno ativo. Encerre a matrícula antes.",
  active_teacher: "É professor ativo. Encerre o vínculo antes.",
  active_staff: "É funcionário ativo. Encerre o vínculo antes.",
  guardian_of_active_student: "É responsável por aluno ativo. Encerre o vínculo familiar antes.",
  open_pre_enrollment: "Tem pré-matrícula em análise. Converta ou recuse antes.",
  payer_of_active_enrollment: "Paga uma matrícula em andamento. Troque o responsável financeiro.",
  open_installments: "Tem parcela em aberto. Receba ou cancele antes.",
  open_privacy_request: "Tem outro pedido de titular em andamento. Responda a ele antes.",
};
/** O que impede a eliminação e o que fazer. */
export const blockerLabel = (code: string) => BLOCKERS[code] ?? code;
