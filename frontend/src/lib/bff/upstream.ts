/**
 * Encaminhamento BFF → API Django (ADR-0011).
 *
 * Regras:
 * - só caminhos sob `/api/v1/`, com segmentos validados (sem `..`, sem codificação ambígua);
 * - lista branca de cabeçalhos nos dois sentidos: `Cookie` e `Set-Cookie` nunca atravessam;
 * - o token vem do cookie httpOnly e vai como `Authorization: Bearer`;
 * - o tenant vai em `X-Tenant`; o backend confere com a claim `tid` do JWT;
 * - o IP do cliente (calculado com os proxies confiáveis) vai em `X-Forwarded-For`, para a
 *   auditoria e o rate limiting; o `X-Forwarded-For` recebido nunca é repassado;
 * - falhas de rede e timeout viram erros no formato padrão, sem detalhes internos.
 */
import { problemResponse } from "@/lib/api/problem";

export const API_PREFIX = "/api/v1/";

/** Limite de corpo aceito pelo BFF; uploads grandes usam URL pré-assinada do S3 (ADR-0012). */
export const MAX_BODY_BYTES = 10 * 1024 * 1024;

const SAFE_SEGMENT = /^[A-Za-z0-9_~-][A-Za-z0-9._~-]*$/;

const FORWARDED_REQUEST_HEADERS = [
  "accept",
  "accept-language",
  "content-type",
  "content-length",
  "if-match",
  "if-none-match",
  "idempotency-key",
] as const;

const FORWARDED_RESPONSE_HEADERS = [
  "content-type",
  "content-disposition",
  "content-language",
  "etag",
  "retry-after",
  "x-request-id",
] as const;

export interface UpstreamContext {
  apiBaseUrl: string;
  tenantSlug: string | null;
  accessToken: string | null;
  requestId: string;
  timeoutMs: number;
  clientIp?: string | null;
  userAgent?: string | null;
  fetchImpl?: typeof fetch;
}

/** Monta a URL de destino; devolve `null` se algum segmento for inseguro. */
export function buildUpstreamUrl(
  apiBaseUrl: string,
  segments: readonly string[],
  search: string,
): URL | null {
  if (segments.length === 0) return null;
  for (const segment of segments) {
    if (!SAFE_SEGMENT.test(segment) || segment === "." || segment === "..") return null;
  }
  const base = new URL(apiBaseUrl);
  const basePath = base.pathname.replace(/\/+$/, "");
  const url = new URL(`${basePath}${API_PREFIX}${segments.join("/")}/`, base);
  url.search = search;
  return url;
}

export function buildUpstreamHeaders(incoming: Headers, context: UpstreamContext): Headers {
  const headers = new Headers();
  for (const name of FORWARDED_REQUEST_HEADERS) {
    const value = incoming.get(name);
    if (value !== null) headers.set(name, value);
  }
  headers.set("X-Request-ID", context.requestId);
  if (context.tenantSlug) headers.set("X-Tenant", context.tenantSlug);
  if (context.accessToken) headers.set("Authorization", `Bearer ${context.accessToken}`);
  if (context.clientIp) headers.set("X-Forwarded-For", context.clientIp);
  if (context.userAgent) headers.set("User-Agent", context.userAgent.slice(0, 256));
  return headers;
}

export function filterResponseHeaders(upstream: Headers): Headers {
  const headers = new Headers();
  for (const name of FORWARDED_RESPONSE_HEADERS) {
    const value = upstream.get(name);
    if (value !== null) headers.set(name, value);
  }
  // Só o que a API declara público (o logotipo) pode ficar em cache; o resto nunca.
  const cacheControl = upstream.get("cache-control") ?? "";
  headers.set("Cache-Control", cacheControl.startsWith("public") ? cacheControl : "no-store");
  return headers;
}

function hasBody(method: string): boolean {
  return !["GET", "HEAD"].includes(method.toUpperCase());
}

export async function forwardToApi(
  request: Request,
  segments: readonly string[],
  context: UpstreamContext,
): Promise<Response> {
  const { requestId } = context;
  const incomingUrl = new URL(request.url);
  const target = buildUpstreamUrl(context.apiBaseUrl, segments, incomingUrl.search);
  if (!target) {
    return problemResponse(404, "not_found", "Recurso não encontrado.", requestId);
  }

  const declaredLength = Number(request.headers.get("content-length") ?? "0");
  if (declaredLength > MAX_BODY_BYTES) {
    return problemResponse(
      413,
      "payload_too_large",
      "O conteúdo enviado é grande demais.",
      requestId,
    );
  }

  const method = request.method.toUpperCase();
  const fetchImpl = context.fetchImpl ?? fetch;
  let upstream: Response;
  try {
    const init: RequestInit & { duplex?: "half" } = {
      method,
      headers: buildUpstreamHeaders(request.headers, context),
      redirect: "manual",
      cache: "no-store",
      signal: AbortSignal.timeout(context.timeoutMs),
    };
    if (hasBody(method) && request.body) {
      init.body = request.body;
      init.duplex = "half";
    }
    upstream = await fetchImpl(target, init);
  } catch (error) {
    const timedOut = error instanceof DOMException && error.name === "TimeoutError";
    return timedOut
      ? problemResponse(
          504,
          "upstream_timeout",
          "O serviço demorou para responder. Tente novamente.",
          requestId,
        )
      : problemResponse(
          502,
          "upstream_unavailable",
          "Serviço temporariamente indisponível. Tente novamente.",
          requestId,
        );
  }

  // Redirecionamentos da API apontam para hosts internos: nunca são repassados.
  if (upstream.status >= 300 && upstream.status < 400) {
    return problemResponse(502, "upstream_redirect", "Resposta inesperada do serviço.", requestId);
  }

  const headers = filterResponseHeaders(upstream.headers);
  if (!headers.has("x-request-id")) headers.set("X-Request-ID", requestId);
  return new Response(upstream.body, { status: upstream.status, headers });
}
