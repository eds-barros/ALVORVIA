import type { StatusTone } from "@/components/ui/status-badge";
import type { components } from "@/lib/api/schema";
import { formatDate } from "@/lib/format";
import { formatCpf } from "@/lib/people";

/** Meus dados no portal e a fila de aprovação da Secretaria (RF-POR-006, HU-POR-003). */
type Schemas = components["schemas"];
export type MyData = Schemas["MyData"];
export type MyDataPerson = Schemas["MyDataPerson"];
export type ChangeField = Schemas["PersonChangeFieldEnum"];
export type ChangeRow = Schemas["ChangeRequestRow"];
export type ChangeDetail = Schemas["ChangeRequestDetail"];
export type ChangePage = Schemas["PersonChangePage"];

export const PORTAL_DATA = "/portal/dados";
export const CHANGES = "/app/pessoas/alteracoes";

const FIELD_LABELS: Record<ChangeField, string> = {
  full_name: "Nome civil",
  social_name: "Nome social",
  birth_date: "Data de nascimento",
  cpf: "CPF",
  rg_number: "RG",
  rg_issuer: "Órgão emissor do RG",
  rg_state: "UF do RG",
  mother_name: "Nome da mãe",
  father_name: "Nome do pai",
};
export const CHANGE_FIELDS = Object.keys(FIELD_LABELS) as ChangeField[];
export const fieldLabel = (field: ChangeField) => FIELD_LABELS[field];

/** "Nome civil, CPF e RG". */
export const fieldList = (fields: readonly ChangeField[]) =>
  new Intl.ListFormat("pt-BR", { type: "conjunction" }).format(fields.map(fieldLabel));

/** Valor de um campo crítico para leitura. */
export function fieldValue(field: ChangeField, value: string | null | undefined): string {
  if (!value) return "Não informado";
  if (field === "birth_date") return formatDate(value);
  return field === "cpf" ? formatCpf(value) : value;
}

/** Comprovantes aceitos com o pedido. */
export const PROOF_KINDS: readonly { value: Schemas["ProofKindEnum"]; label: string }[] = [
  { value: "rg", label: "RG" },
  { value: "cpf", label: "CPF" },
  { value: "birth_certificate", label: "Certidão de nascimento" },
  { value: "other", label: "Outro documento" },
];

const STATUS: Record<ChangeRow["status"], { label: string; tone: StatusTone }> = {
  pending: { label: "Aguardando", tone: "warning" },
  approved: { label: "Aprovada", tone: "success" },
  rejected: { label: "Recusada", tone: "neutral" },
  cancelled: { label: "Cancelada", tone: "neutral" },
};
export const changeStatus = (status: ChangeRow["status"]) => STATUS[status];

/** Só os campos que a pessoa mudou: a API recusa o pedido vazio, e o resto não precisa sair do aparelho. */
export function changedFields(current: MyData["identity"], form: FormData): FormData {
  const body = new FormData();
  for (const field of CHANGE_FIELDS) {
    const value = String(form.get(field) ?? "").trim();
    if (value !== (current[field] ?? "")) body.set(field, value);
  }
  return body;
}
