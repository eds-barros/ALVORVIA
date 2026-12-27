/**
 * Chamadas do navegador ao BFF (`/api/bff/*` e `/api/auth/*`), com erros no formato padrão.
 */
import { isProblem } from "@/lib/api/problem";

export interface BffError {
  status: number;
  code: string;
  detail: string;
  /** Erros por campo (`{campo: [mensagens]}`), quando a API os informa. */
  fieldErrors: Record<string, string>;
  retryAfterSeconds: number | null;
}

export type BffResult<T> = { ok: true; status: number; data: T } | { ok: false; error: BffError };

export const NETWORK_ERROR: BffError = {
  status: 0,
  code: "network_error",
  detail: "Sem conexão com o servidor. Verifique sua internet e tente novamente.",
  fieldErrors: {},
  retryAfterSeconds: null,
};

function fieldErrorsOf(errors: unknown): Record<string, string> {
  const result: Record<string, string> = {};
  if (typeof errors !== "object" || errors === null) return result;
  for (const [field, value] of Object.entries(errors as Record<string, unknown>)) {
    if (Array.isArray(value) && typeof value[0] === "string") result[field] = value[0];
    else if (typeof value === "string") result[field] = value;
  }
  return result;
}

export async function toBffResult<T>(response: Response): Promise<BffResult<T>> {
  const text = await response.text();
  let body: unknown = null;
  if (text) {
    try {
      body = JSON.parse(text);
    } catch {
      body = null;
    }
  }
  if (response.ok) return { ok: true, status: response.status, data: body as T };
  const retryAfter = Number(response.headers.get("retry-after"));
  return {
    ok: false,
    error: {
      status: response.status,
      code: isProblem(body) ? body.code : "unexpected_error",
      detail: isProblem(body) ? body.detail : "Não foi possível concluir a operação.",
      fieldErrors: isProblem(body) ? fieldErrorsOf(body.errors) : {},
      retryAfterSeconds: Number.isFinite(retryAfter) && retryAfter > 0 ? retryAfter : null,
    },
  };
}

async function send<T>(url: string, method: string, body?: unknown): Promise<BffResult<T>> {
  try {
    const init: RequestInit = { method, credentials: "same-origin", headers: {} };
    if (body !== undefined) {
      init.headers = { "Content-Type": "application/json" };
      init.body = JSON.stringify(body);
    }
    return await toBffResult<T>(await fetch(url, init));
  } catch {
    return { ok: false, error: NETWORK_ERROR };
  }
}

/** Endereço no BFF, sem a barra final da API: com ela, o Next responderia antes um redirecionamento (308). */
function bffUrl(path: string): string {
  const [route = "", ...query] = path.split("?");
  return ["/api/bff/" + route.replace(/^\/+|\/+$/g, ""), ...query].join("?");
}

/** `path` relativo a `/api/v1/`, sem barra final: `access/users`, `access/users/<id>/roles`. */
export function bff<T = unknown>(
  method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE",
  path: string,
  body?: unknown,
): Promise<BffResult<T>> {
  return send<T>(bffUrl(path), method, body);
}

/** Baixa um arquivo gerado pela API. O erro volta no formato padrão, em vez de abrir uma página em branco. */
export async function bffDownload(path: string, filename: string): Promise<BffResult<null>> {
  try {
    const response = await fetch(bffUrl(path), { credentials: "same-origin" });
    if (!response.ok) return await toBffResult<null>(response);
    const file = await response.blob();
    // Gerenciadores de download (IDM) assumem o arquivo e devolvem uma resposta vazia.
    if (file.size === 0) return { ok: true, status: response.status, data: null };
    const url = URL.createObjectURL(file);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    link.click();
    // O navegador precisa do endereço até começar a gravar.
    setTimeout(() => URL.revokeObjectURL(url), 10_000);
    return { ok: true, status: response.status, data: null };
  } catch {
    return { ok: false, error: NETWORK_ERROR };
  }
}

export function authAction<T = unknown>(action: string, body: unknown = {}): Promise<BffResult<T>> {
  return send<T>(`/api/auth/${action}`, "POST", body);
}

/** Sessão encerrada no meio do uso: volta ao login preservando a página atual. */
export function redirectToLogin(): void {
  const next = `${window.location.pathname}${window.location.search}`;
  // Navegação completa de propósito: descarta o cache do roteador com dados da sessão encerrada.
  // eslint-disable-next-line @next/next/no-location-assign-relative-destination
  window.location.assign(`/login?next=${encodeURIComponent(next)}`);
}
