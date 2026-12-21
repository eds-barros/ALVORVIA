import type { StatusLabel } from "@/lib/labels";

/** Importação de cadastros legados (HU-IMP-001, T-180 e T-181). */

const JOB_STATUS: Record<string, StatusLabel> = {
  validated: { label: "Aguardando confirmação", tone: "warning" },
  importing: { label: "Importando", tone: "info" },
  completed: { label: "Concluída", tone: "success" },
  failed: { label: "Falhou", tone: "danger" },
  cancelled: { label: "Cancelada", tone: "neutral" },
};

const ROW_STATUS: Record<string, StatusLabel> = {
  valid: { label: "Válida", tone: "success" },
  warning: { label: "Com aviso", tone: "warning" },
  invalid: { label: "Rejeitada", tone: "danger" },
  imported: { label: "Importada", tone: "success" },
  failed: { label: "Falhou na gravação", tone: "danger" },
};

export const jobStatus = (value: string): StatusLabel =>
  JOB_STATUS[value] ?? { label: value, tone: "neutral" };

export const rowStatus = (value: string): StatusLabel =>
  ROW_STATUS[value] ?? { label: value, tone: "neutral" };

/** Filtros do relatório, na ordem da tela T-181. */
export const ROW_FILTERS = [
  { value: "invalid", label: "Rejeitadas" },
  { value: "warning", label: "Com aviso" },
  { value: "valid", label: "Válidas" },
  { value: "imported", label: "Importadas" },
  { value: "failed", label: "Falhas" },
  { value: "all", label: "Todas" },
] as const;

export const ROW_PAGE_SIZE = 100;

/** Limites exibidos ao usuário; o backend valida (IMPORTS_MAX_BYTES e IMPORTS_MAX_ROWS). */
export const MAX_IMPORT_MB = 5;
export const MAX_IMPORT_ROWS = 5000;
export const ACCEPTED_SHEETS =
  ".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet";

/** Quantas linhas serão gravadas ao confirmar (válidas e com aviso). */
export function readyRows(job: { valid_rows: number; warning_rows: number }): number {
  return job.valid_rows + job.warning_rows;
}

/** Endereço de download pelo BFF (o navegador envia o cookie de sessão). */
export function importFileUrl(path: string, format: "xlsx" | "csv" = "xlsx"): string {
  return `/api/bff/imports/${path.replace(/^\/+|\/+$/g, "")}?file_format=${format}`;
}

const FIELD_NAMES: Record<string, string> = {
  id_legado: "identificador na origem",
  nome: "nome",
  nome_social: "nome social",
  data_nascimento: "data de nascimento",
  cpf: "CPF",
  sexo: "sexo",
  email: "e-mail",
  telefone: "telefone",
  mae: "mãe",
  pai: "pai",
  parentesco: "parentesco",
  legal: "responsável legal",
  financeiro: "responsável financeiro",
};

/** Nome legível do campo da planilha no relatório. */
export function fieldLabel(field: string): string {
  if (!field) return "Linha";
  if (field === "unidade_codigo") return "Unidade";
  const [, slot, rest] = /^responsavel(\d)_(.+)$/.exec(field) ?? [];
  if (slot && rest) return `Responsável ${slot}: ${FIELD_NAMES[rest] ?? rest}`;
  const name = field.replace(/^aluno_/, "");
  return `Aluno: ${FIELD_NAMES[name] ?? name}`;
}
