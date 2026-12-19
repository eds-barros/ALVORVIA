/**
 * Chamadas do servidor Next.js (BFF e componentes de servidor) à API Django.
 *
 * Usado quando o BFF precisa **ler** a resposta, como nas rotas de autenticação, que guardam
 * os tokens em cookies em vez de repassá-los, e nas páginas renderizadas no servidor.
 * O proxy genérico `/api/bff/*` continua repassando o corpo em fluxo (`bff/upstream.ts`).
 */
import type { ServerConfig } from "@/lib/config";

export interface ApiCallContext {
  config: ServerConfig;
  tenantSlug: string | null;
  requestId: string;
  accessToken?: string | null;
  clientIp?: string | null;
  userAgent?: string | null;
  fetchImpl?: typeof fetch;
}

export type ApiResult =
  | { kind: "response"; status: number; body: unknown; headers: Headers }
  | { kind: "unavailable"; timedOut: boolean };

const MAX_USER_AGENT = 256;

export function apiUrl(config: ServerConfig, path: string): URL {
  const base = new URL(config.API_INTERNAL_URL);
  const basePath = base.pathname.replace(/\/+$/, "");
  const [pathname, search = ""] = path.replace(/^\/+/, "").split("?", 2);
  const url = new URL(`${basePath}/api/v1/${pathname}`, base);
  url.search = search;
  return url;
}

export function apiHeaders(context: ApiCallContext, withJsonBody: boolean): Headers {
  const headers = new Headers({ Accept: "application/json", "X-Request-ID": context.requestId });
  if (withJsonBody) headers.set("Content-Type", "application/json");
  if (context.tenantSlug) headers.set("X-Tenant", context.tenantSlug);
  if (context.accessToken) headers.set("Authorization", `Bearer ${context.accessToken}`);
  if (context.clientIp) headers.set("X-Forwarded-For", context.clientIp);
  if (context.userAgent) headers.set("User-Agent", context.userAgent.slice(0, MAX_USER_AGENT));
  return headers;
}

export async function callApi(
  method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE",
  path: string,
  body: unknown,
  context: ApiCallContext,
): Promise<ApiResult> {
  const fetchImpl = context.fetchImpl ?? fetch;
  const withBody = body !== undefined && method !== "GET";
  try {
    const response = await fetchImpl(apiUrl(context.config, path), {
      method,
      headers: apiHeaders(context, withBody),
      body: withBody ? JSON.stringify(body) : null,
      redirect: "manual",
      cache: "no-store",
      signal: AbortSignal.timeout(context.config.API_TIMEOUT_MS),
    });
    const text = await response.text();
    let parsed: unknown = null;
    if (text) {
      try {
        parsed = JSON.parse(text);
      } catch {
        parsed = null;
      }
    }
    return { kind: "response", status: response.status, body: parsed, headers: response.headers };
  } catch (error) {
    const timedOut = error instanceof DOMException && error.name === "TimeoutError";
    return { kind: "unavailable", timedOut };
  }
}
