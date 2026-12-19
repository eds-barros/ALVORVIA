/**
 * Rótulos e utilidades do cadastro de pessoas (docs/modulos/pessoas.md).
 * Os valores espelham as opções dos models em `apps/people/models.py`.
 */
import { NETWORK_ERROR, toBffResult, type BffResult } from "@/lib/client/bff";

export interface Option {
  value: string;
  label: string;
}

export const SEX_OPTIONS: readonly Option[] = [
  { value: "not_informed", label: "Não informado" },
  { value: "female", label: "Feminino" },
  { value: "male", label: "Masculino" },
];

export const RACE_OPTIONS: readonly Option[] = [
  { value: "not_declared", label: "Não declarada" },
  { value: "white", label: "Branca" },
  { value: "black", label: "Preta" },
  { value: "brown", label: "Parda" },
  { value: "yellow", label: "Amarela" },
  { value: "indigenous", label: "Indígena" },
];

export const CONTACT_KINDS: readonly Option[] = [
  { value: "mobile", label: "Celular" },
  { value: "whatsapp", label: "WhatsApp" },
  { value: "phone", label: "Telefone fixo" },
  { value: "email", label: "E-mail" },
];

export const ADDRESS_KINDS: readonly Option[] = [
  { value: "residential", label: "Residencial" },
  { value: "commercial", label: "Comercial" },
  { value: "billing", label: "Cobrança" },
];

export const STUDENT_STATUS: readonly Option[] = [
  { value: "prospect", label: "Candidato" },
  { value: "active", label: "Ativo" },
  { value: "inactive", label: "Inativo" },
  { value: "graduated", label: "Concluinte" },
  { value: "transferred", label: "Transferido" },
];

export const RELATIONSHIPS: readonly Option[] = [
  { value: "mother", label: "Mãe" },
  { value: "father", label: "Pai" },
  { value: "legal_guardian", label: "Tutor(a) legal" },
  { value: "grandparent", label: "Avó/Avô" },
  { value: "sibling", label: "Irmã(o)" },
  { value: "stepparent", label: "Madrasta/Padrasto" },
  { value: "self", label: "O próprio aluno" },
  { value: "other", label: "Outro" },
];

export const DEGREES: readonly Option[] = [
  { value: "high_school", label: "Ensino médio / magistério" },
  { value: "bachelor", label: "Graduação" },
  { value: "specialist", label: "Especialização" },
  { value: "master", label: "Mestrado" },
  { value: "doctorate", label: "Doutorado" },
];

export const REGIMES: readonly Option[] = [
  { value: "hourly", label: "Horista" },
  { value: "part_time", label: "Tempo parcial" },
  { value: "full_time", label: "Tempo integral" },
];

export const SPECIAL_NEEDS: readonly Option[] = [
  { value: "physical", label: "Deficiência física" },
  { value: "visual", label: "Deficiência visual" },
  { value: "hearing", label: "Deficiência auditiva" },
  { value: "intellectual", label: "Deficiência intelectual" },
  { value: "multiple", label: "Deficiência múltipla" },
  { value: "autism", label: "Transtorno do espectro autista" },
  { value: "gifted", label: "Altas habilidades/superdotação" },
  { value: "other", label: "Outra" },
];

export const APPLIES_TO: readonly Option[] = [
  { value: "both", label: "Avaliações e sala de aula" },
  { value: "assessment", label: "Avaliações" },
  { value: "classroom", label: "Sala de aula" },
];

export const DOCUMENT_KINDS: readonly Option[] = [
  { value: "rg", label: "RG" },
  { value: "cpf", label: "CPF" },
  { value: "birth_certificate", label: "Certidão de nascimento" },
  { value: "proof_of_address", label: "Comprovante de residência" },
  { value: "school_transcript", label: "Histórico escolar" },
  { value: "vaccination_card", label: "Carteira de vacinação" },
  { value: "court_order", label: "Decisão judicial" },
  { value: "medical_report", label: "Laudo médico" },
  { value: "other", label: "Outro" },
];

export const ROLE_LABELS: Readonly<Record<string, string>> = {
  student: "Aluno",
  guardian: "Responsável",
  teacher: "Professor",
  staff: "Funcionário",
};

const PENDING_LABELS: Readonly<Record<string, string>> = {
  legal_guardian_missing: "Falta responsável legal (aluno menor de idade)",
  birth_date_missing: "Falta a data de nascimento",
};

export function labelOf(options: readonly Option[], value: string | null | undefined): string {
  return options.find((o) => o.value === value)?.label ?? value ?? "—";
}

export function pendingLabel(code: string): string {
  return PENDING_LABELS[code] ?? code;
}

export function rolesLabel(roles: readonly string[]): string {
  return roles.length ? roles.map((r) => ROLE_LABELS[r] ?? r).join(", ") : "Sem papel";
}

/** CPF com máscara visual (o mascaramento de privacidade é feito pela API). */
export function formatCpf(value: string | null | undefined): string {
  if (!value) return "—";
  return /^\d{11}$/.test(value)
    ? `${value.slice(0, 3)}.${value.slice(3, 6)}.${value.slice(6, 9)}-${value.slice(9)}`
    : value;
}

export function formatCep(value: string): string {
  return /^\d{8}$/.test(value) ? `${value.slice(0, 5)}-${value.slice(5)}` : value;
}

export function formatPhone(value: string): string {
  const d = value.replace(/\D/g, "");
  if (d.length === 11) return `(${d.slice(0, 2)}) ${d.slice(2, 7)}-${d.slice(7)}`;
  if (d.length === 10) return `(${d.slice(0, 2)}) ${d.slice(2, 6)}-${d.slice(6)}`;
  return value;
}

export function formatBytes(size: number): string {
  if (size < 1024) return `${size} B`;
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(0)} KB`;
  return `${(size / (1024 * 1024)).toFixed(1)} MB`;
}

/** Idade completa em anos na data de referência. */
export function ageOn(birthDate: string, reference: Date = new Date()): number {
  const [y, m, d] = birthDate.split("-").map(Number) as [number, number, number];
  let age = reference.getFullYear() - y;
  const month = reference.getMonth() + 1;
  if (month < m || (month === m && reference.getDate() < d)) age -= 1;
  return age;
}

/**
 * URL de download devolvida pela API → URL que o navegador abre. A URL do S3 é absoluta e vai
 * direto; a do armazenamento local é da própria API e passa pelo BFF.
 */
export function browserDownloadUrl(url: string): string {
  return url.startsWith("/api/v1/") ? `/api/bff/${url.slice("/api/v1/".length)}` : url;
}

/** Envio multipart ao BFF (o navegador define o `Content-Type` com o boundary). */
export async function uploadForm<T>(
  method: "POST" | "PUT",
  path: string,
  form: FormData,
): Promise<BffResult<T>> {
  try {
    const response = await fetch(`/api/bff/${path.replace(/^\/+|\/+$/g, "")}`, {
      method,
      credentials: "same-origin",
      body: form,
    });
    return await toBffResult<T>(response);
  } catch {
    return { ok: false, error: NETWORK_ERROR };
  }
}

/** Limite exibido ao usuário; o backend valida (DOCUMENTS_MAX_BYTES). */
export const MAX_UPLOAD_MB = 8;
export const ACCEPTED_FILES = "application/pdf,image/jpeg,image/png,image/webp";
export const ACCEPTED_IMAGES = "image/jpeg,image/png,image/webp";
