import type { components } from "@/lib/api/schema";
import { formatMoney } from "@/lib/format";

/** Portal do aluno e do responsável (RF-POR-001). */

export type PortalContext = components["schemas"]["PortalContext"];
export type PortalStudent = components["schemas"]["PortalStudent"];

/** Cookie com o aluno escolhido no seletor. Só uma preferência: a API confere o vínculo. */
export const STUDENT_COOKIE = "alvorvia_portal_student";

/** Aluno escolhido: o do cookie, se ainda vinculado; senão, o primeiro. */
export function selectedStudent(
  students: readonly PortalStudent[],
  cookieValue: string | undefined,
): PortalStudent | null {
  return students.find((s) => s.id === cookieValue) ?? students[0] ?? null;
}

/** "12x de R$ 833,33" ou "R$ 9.000,00 em 1 parcela". O arredondamento fica na última parcela. */
export function planHeadline(
  plan: Pick<components["schemas"]["PlanOffer"], "installments" | "total_amount">,
): string {
  const count = plan.installments.length;
  return count > 1
    ? `${count}x de ${formatMoney(plan.installments[0]!.amount)}`
    : `${formatMoney(plan.total_amount)} em 1 parcela`;
}

const RELATIONSHIPS: Record<string, string> = {
  self: "Você",
  mother: "Mãe",
  father: "Pai",
  legal_guardian: "Tutor(a) legal",
  grandparent: "Avó/Avô",
  sibling: "Irmã(o)",
  stepparent: "Madrasta/Padrasto",
  other: "Responsável",
};

/** Como o usuário se relaciona com o aluno, do ponto de vista dele. */
export const relationshipLabel = (value: string) => RELATIONSHIPS[value] ?? "Responsável";

/** URL do portal de outra instituição (mesmo esquema e porta da atual). */
export function institutionUrl(domain: string, current: URL | null): string {
  const protocol = current?.protocol ?? "https:";
  const port = current?.port ? `:${current.port}` : "";
  return `${protocol}//${domain}${port}/portal`;
}

/** Converte a chave pública VAPID (base64url) para o formato do `pushManager.subscribe`. */
export function vapidKeyBytes(base64url: string): Uint8Array<ArrayBuffer> {
  const padded = base64url
    .replace(/-/g, "+")
    .replace(/_/g, "/")
    .padEnd(Math.ceil(base64url.length / 4) * 4, "=");
  const raw = atob(padded);
  const bytes = new Uint8Array(new ArrayBuffer(raw.length));
  for (let i = 0; i < raw.length; i += 1) bytes[i] = raw.charCodeAt(i);
  return bytes;
}
