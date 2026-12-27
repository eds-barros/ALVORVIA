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

export type ImportKind = "students_guardians" | "current_enrollments" | "open_balances";

/** Permissão, lugar no menu e textos de cada tipo de lote. */
export const IMPORT_KINDS = {
  students_guardians: {
    permission: "imports.job.manage",
    parent: { label: "Importação", href: "/app/importacao" },
    confirm: (ready: number) => `${ready} aluno(s) serão cadastrados com seus responsáveis.`,
    irreversible: "Os cadastros criados não são desfeitos automaticamente.",
    resend: "os alunos já importados são reconhecidos e ficam de fora.",
  },
  current_enrollments: {
    permission: "imports.enrollment.manage",
    parent: { label: "Importar matrículas", href: "/app/importacao/matriculas" },
    confirm: (ready: number) =>
      `${ready} aluno(s) ficam matriculados e ativos nas turmas, sem contrato nem parcelas.`,
    irreversible: "Para desfazer uma matrícula, registre o cancelamento na página dela.",
    resend: "os alunos já matriculados são reconhecidos e ficam de fora.",
  },
  open_balances: {
    permission: "imports.balance.manage",
    parent: { label: "Importar saldos", href: "/app/financeiro/saldos" },
    confirm: (ready: number) =>
      `${ready} saldo(s) serão lançados no Financeiro, e as famílias passam a vê-los no portal.`,
    irreversible: "Para desfazer um saldo, cancele-o na lista de parcelas.",
    resend: "os títulos já importados são reconhecidos e ficam de fora.",
  },
} as const;

/** Endereço de download pelo BFF (o navegador envia o cookie de sessão). */
export function importFileUrl(
  path: string,
  format: "xlsx" | "csv" = "xlsx",
  kind: ImportKind = "students_guardians",
): string {
  const query = kind === "students_guardians" ? "" : `&kind=${kind}`;
  return `/api/bff/imports/${path.replace(/^\/+|\/+$/g, "")}?file_format=${format}${query}`;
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

/** Colunas das planilhas de matrículas e de saldos. */
const OTHER_FIELDS: Record<string, string> = {
  periodo: "Período letivo",
  turma: "Turma",
  titulo_id_legado: "Identificador do título",
  aluno_ra: "RA do aluno",
  responsavel_id_legado: "Identificador de quem paga",
  responsavel_cpf: "CPF de quem paga",
  descricao: "Descrição",
  vencimento: "Vencimento",
  valor_em_aberto: "Valor em aberto",
};

/** Nome legível do campo da planilha no relatório. */
export function fieldLabel(field: string): string {
  if (!field) return "Linha";
  if (field === "unidade_codigo") return "Unidade";
  if (OTHER_FIELDS[field]) return OTHER_FIELDS[field];
  const [, slot, rest] = /^responsavel(\d)_(.+)$/.exec(field) ?? [];
  if (slot && rest) return `Responsável ${slot}: ${FIELD_NAMES[rest] ?? rest}`;
  const name = field.replace(/^aluno_/, "");
  return `Aluno: ${FIELD_NAMES[name] ?? name}`;
}
