import type { StatusLabel } from "@/lib/labels";

/** Comunicados, canais e categorias de notificação (RF-COM-001 a 003). */

const ANNOUNCEMENT_STATUS: Record<string, StatusLabel> = {
  draft: { label: "Rascunho", tone: "warning" },
  published: { label: "Publicado", tone: "success" },
  archived: { label: "Arquivado", tone: "neutral" },
};

export const announcementStatus = (value: string): StatusLabel =>
  ANNOUNCEMENT_STATUS[value] ?? { label: value, tone: "neutral" };

export const ANNOUNCEMENT_FILTERS = [
  { value: "", label: "Todos" },
  { value: "draft", label: "Rascunhos" },
  { value: "published", label: "Publicados" },
  { value: "archived", label: "Arquivados" },
] as const;

const CHANNELS: Record<string, string> = { email: "E-mail", push: "Notificação no celular" };
const CATEGORIES: Record<string, string> = { announcement: "Comunicados" };

export const channelLabel = (value: string) => CHANNELS[value] ?? value;
export const categoryLabel = (value: string) => CATEGORIES[value] ?? value;

/** Push só é entregue a partir do C3.2 (portal PWA); a preferência já pode ser registrada. */
export const PUSH_PENDING_HINT = "Disponível quando o aplicativo do portal for instalado.";

interface Audience {
  unit_names: readonly string[];
  role_codes: readonly string[];
  class_group_ids: readonly string[];
}

/** Resumo legível do público: unidades, perfis e turmas. */
export function audienceSummary(
  announcement: Audience,
  roleNames: Readonly<Record<string, string>>,
): string {
  const units = announcement.unit_names.length
    ? announcement.unit_names.join(", ")
    : "Todas as unidades";
  const roles = announcement.role_codes.length
    ? announcement.role_codes.map((code) => roleNames[code] ?? code).join(", ")
    : "todos os perfis";
  const groups = announcement.class_group_ids.length
    ? ` · ${announcement.class_group_ids.length} turma(s)`
    : "";
  return `${units} · ${roles}${groups}`;
}
