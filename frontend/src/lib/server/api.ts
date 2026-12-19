import "server-only";

import { cookies, headers } from "next/headers";

import { callApi } from "@/lib/auth/api";
import { clientIpFrom } from "@/lib/client-ip";
import { getServerConfig } from "@/lib/config";
import { ensureRequestId } from "@/lib/request-id";
import { getPageRequestContext } from "@/lib/server/request-context";
import { sessionCookieNames } from "@/lib/session";

export type ServerApiResult<T> =
  { ok: true; status: number; data: T } | { ok: false; status: number; code: string | null };

/**
 * GET na API a partir de um componente de servidor, com o access token do cookie (já
 * renovado pelo `proxy.ts`) e o tenant do host. Nunca repassa o token ao navegador.
 */
export async function serverApiGet<T>(path: string): Promise<ServerApiResult<T>> {
  const config = getServerConfig();
  const [context, jar, h] = await Promise.all([getPageRequestContext(), cookies(), headers()]);
  const names = sessionCookieNames(config.SESSION_COOKIE_SECURE);
  const result = await callApi("GET", path, undefined, {
    config,
    tenantSlug: context.tenantSlug,
    requestId: ensureRequestId(context.requestId ?? null),
    accessToken: jar.get(names.access)?.value ?? null,
    clientIp: clientIpFrom(h, config.TRUSTED_PROXY_COUNT),
    userAgent: h.get("user-agent"),
  });
  if (result.kind === "unavailable")
    return { ok: false, status: 503, code: "upstream_unavailable" };
  if (result.status >= 200 && result.status < 300) {
    return { ok: true, status: result.status, data: result.body as T };
  }
  const body = result.body as { code?: unknown } | null;
  return {
    ok: false,
    status: result.status,
    code: body && typeof body.code === "string" ? body.code : null,
  };
}
