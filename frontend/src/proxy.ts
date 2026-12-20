import { NextResponse, type NextRequest } from "next/server";

import { ensureFreshSession } from "@/lib/auth/fresh-session";
import { clientIpFrom } from "@/lib/client-ip";
import { getServerConfig } from "@/lib/config";
import { buildCsp, generateNonce } from "@/lib/csp";
import { INTERNAL_HEADERS } from "@/lib/internal-headers";
import { ensureRequestId } from "@/lib/request-id";
import { homePathFor, isAreaAllowed, isProtectedPath, safeNextPath } from "@/lib/routing";
import { clearSessionCookies, sessionCookieNames, withCookies } from "@/lib/session";
import { resolveHost } from "@/lib/tenant";

function withSecurityHeaders(response: NextResponse, csp: string, requestId: string): NextResponse {
  response.headers.set("Content-Security-Policy", csp);
  response.headers.set("X-Request-ID", requestId);
  return response;
}

/**
 * Executado antes de cada página (não nas rotas `/api`, ver `config.matcher`):
 * 1. resolve o host em tenant, console ou desconhecido;
 * 2. bloqueia áreas que não pertencem ao host;
 * 3. exige cookie de sessão nas áreas protegidas (a validação real do token é do backend);
 * 4. renova o access token pelo refresh quando falta ou está para expirar, gravando os
 *    cookies novos na resposta e repassando-os às páginas na mesma requisição;
 * 5. gera nonce, CSP e X-Request-ID.
 */
export async function proxy(request: NextRequest): Promise<NextResponse> {
  const config = getServerConfig();
  const nonce = generateNonce();
  const csp = buildCsp(nonce, {
    dev: process.env.NODE_ENV === "development",
    filesOrigin: process.env.DOCUMENTS_FILES_ORIGIN,
  });
  const requestId = ensureRequestId(request.headers.get("x-request-id"));
  const { pathname, search } = request.nextUrl;

  const host = resolveHost(request.headers.get("host"), {
    baseDomain: config.ALVORVIA_BASE_DOMAIN,
    consoleHost: config.ALVORVIA_CONSOLE_HOST,
  });

  if (!isAreaAllowed(host, pathname)) {
    return withSecurityHeaders(
      NextResponse.rewrite(new URL("/nao-encontrado", request.url), { status: 404 }),
      csp,
      requestId,
    );
  }

  if (pathname === "/") {
    return withSecurityHeaders(
      NextResponse.redirect(new URL(homePathFor(host), request.url)),
      csp,
      requestId,
    );
  }

  const requestHeaders = new Headers(request.headers);
  let renewedCookies: string[] = [];

  if (isProtectedPath(pathname)) {
    const secure = config.SESSION_COOKIE_SECURE;
    const names = sessionCookieNames(secure);
    const toLogin = (clear: boolean) => {
      const login = new URL("/login", request.url);
      login.searchParams.set("next", safeNextPath(`${pathname}${search}`, homePathFor(host)));
      const response = NextResponse.redirect(login);
      if (clear)
        for (const cookie of clearSessionCookies(secure))
          response.headers.append("Set-Cookie", cookie);
      return withSecurityHeaders(response, csp, requestId);
    };
    if (!request.cookies.has(names.access) && !request.cookies.has(names.refresh)) {
      return toLogin(false);
    }
    const session = await ensureFreshSession(request.headers, {
      config,
      tenantSlug: host.kind === "tenant" ? host.slug : null,
      requestId,
      clientIp: clientIpFrom(request.headers, config.TRUSTED_PROXY_COUNT),
      userAgent: request.headers.get("user-agent"),
    });
    if (session.rejected) return toLogin(true);
    if (session.renewed) {
      renewedCookies = session.cookies;
      requestHeaders.set(
        "cookie",
        withCookies(request.headers.get("cookie"), {
          [names.access]: session.renewed.access,
          [names.refresh]: session.renewed.refresh,
        }),
      );
    }
  }

  for (const name of Object.values(INTERNAL_HEADERS)) requestHeaders.delete(name);
  requestHeaders.set(INTERNAL_HEADERS.nonce, nonce);
  requestHeaders.set(INTERNAL_HEADERS.requestId, requestId);
  requestHeaders.set(INTERNAL_HEADERS.area, host.kind);
  if (host.kind === "tenant") requestHeaders.set(INTERNAL_HEADERS.tenant, host.slug);
  requestHeaders.set("Content-Security-Policy", csp);

  const response = NextResponse.next({ request: { headers: requestHeaders } });
  for (const cookie of renewedCookies) response.headers.append("Set-Cookie", cookie);
  return withSecurityHeaders(response, csp, requestId);
}

export const config = {
  matcher: [
    {
      source:
        "/((?!api/|_next/static|_next/image|favicon.ico|icons/|sw\\.js$|offline\\.html$|.*\\.(?:png|svg|ico|webmanifest|txt)$).*)",
      missing: [
        { type: "header", key: "next-router-prefetch" },
        { type: "header", key: "purpose", value: "prefetch" },
      ],
    },
  ],
};
