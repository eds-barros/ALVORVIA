import { problemResponse } from "@/lib/api/problem";
import { isSafeMethod, isSameOriginRequest } from "@/lib/bff/csrf";
import { ensureFreshSession, withLeadingCookies } from "@/lib/auth/fresh-session";
import { forwardToApi } from "@/lib/bff/upstream";
import { clientIpFrom } from "@/lib/client-ip";
import type { ServerConfig } from "@/lib/config";
import { ensureRequestId } from "@/lib/request-id";
import { readCookie } from "@/lib/session";
import { resolveHost } from "@/lib/tenant";

/** Mantido aqui por compatibilidade; a implementação vive em `@/lib/session`. */
export { readCookie };

/**
 * Rotas de `/api/v1/auth/*` que o proxy genérico aceita. As demais devolvem tokens e só
 * podem ser chamadas pelas rotas dedicadas `/api/auth/<ação>`, que os guardam em cookies.
 */
const AUTH_PASSTHROUGH: ReadonlySet<string> = new Set(["GET session", "POST password/change"]);

export function isBlockedAuthPath(method: string, segments: readonly string[]): boolean {
  if (segments[0] !== "auth") return false;
  return !AUTH_PASSTHROUGH.has(`${method.toUpperCase()} ${segments.slice(1).join("/")}`);
}

/** Validações comuns às rotas do BFF: host conhecido e mesma origem em métodos que alteram estado. */
export function guardBffRequest(
  request: Request,
  config: ServerConfig,
): { ok: true; requestId: string; tenantSlug: string | null } | { ok: false; response: Response } {
  const requestId = ensureRequestId(request.headers.get("x-request-id"));
  const rawHost = request.headers.get("host") ?? "";
  const host = resolveHost(rawHost, {
    baseDomain: config.ALVORVIA_BASE_DOMAIN,
    consoleHost: config.ALVORVIA_CONSOLE_HOST,
  });
  if (host.kind === "unknown") {
    return {
      ok: false,
      response: problemResponse(404, "not_found", "Recurso não encontrado.", requestId),
    };
  }
  if (!isSafeMethod(request.method) && !isSameOriginRequest(request.headers, rawHost)) {
    return {
      ok: false,
      response: problemResponse(
        403,
        "csrf_failed",
        "Requisição de origem não permitida.",
        requestId,
      ),
    };
  }
  return { ok: true, requestId, tenantSlug: host.kind === "tenant" ? host.slug : null };
}

export async function handleBffRequest(
  request: Request,
  segments: readonly string[],
  config: ServerConfig,
  fetchImpl?: typeof fetch,
): Promise<Response> {
  const guard = guardBffRequest(request, config);
  if (!guard.ok) return guard.response;
  if (isBlockedAuthPath(request.method, segments)) {
    return problemResponse(404, "not_found", "Recurso não encontrado.", guard.requestId);
  }
  const clientIp = clientIpFrom(request.headers, config.TRUSTED_PROXY_COUNT);
  const userAgent = request.headers.get("user-agent");
  const session = await ensureFreshSession(request.headers, {
    config,
    tenantSlug: guard.tenantSlug,
    requestId: guard.requestId,
    clientIp,
    userAgent,
    ...(fetchImpl ? { fetchImpl } : {}),
  });
  // Refresh recusado: segue sem token (a API responde 401) e não apaga os cookies, pois uma
  // requisição paralela pode ter acabado de gravar o par renovado (ver `auth/refresh.ts`).
  const response = await forwardToApi(request, segments, {
    apiBaseUrl: config.API_INTERNAL_URL,
    tenantSlug: guard.tenantSlug,
    accessToken: session.access,
    requestId: guard.requestId,
    timeoutMs: config.API_TIMEOUT_MS,
    clientIp,
    userAgent,
    ...(fetchImpl ? { fetchImpl } : {}),
  });
  return withLeadingCookies(response, session.cookies);
}
