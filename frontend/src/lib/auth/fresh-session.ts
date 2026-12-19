/**
 * Garante um access token válido antes de chamar a API, renovando pelo refresh quando o
 * atual falta ou expira em menos de 30 s. Usado pelo proxy das páginas, pelo BFF e pelas
 * ações autenticadas de `/api/auth/*`.
 */
import type { ApiCallContext } from "@/lib/auth/api";
import { isAccessTokenFresh } from "@/lib/auth/jwt";
import { refreshTokens } from "@/lib/auth/refresh";
import {
  readCookie,
  sessionCookieNames,
  sessionSetCookies,
  type IssuedTokens,
} from "@/lib/session";

export interface FreshSession {
  /** Token a usar na chamada (pode ser nulo: a API responde 401). */
  access: string | null;
  refresh: string | null;
  /** `Set-Cookie` a devolver ao navegador quando houve renovação. */
  cookies: string[];
  /** Tokens novos, para repassar às páginas na mesma requisição. */
  renewed: IssuedTokens | null;
  /** O refresh foi recusado pela API (sessão encerrada ou revogada). */
  rejected: boolean;
}

export async function ensureFreshSession(
  headers: Headers,
  api: ApiCallContext,
  nowSeconds?: number,
): Promise<FreshSession> {
  const secure = api.config.SESSION_COOKIE_SECURE;
  const names = sessionCookieNames(secure);
  const access = readCookie(headers, names.access);
  const refresh = readCookie(headers, names.refresh);
  const base = { access, refresh, cookies: [], renewed: null, rejected: false };
  if (isAccessTokenFresh(access, nowSeconds) || !refresh) return base;

  const outcome = await refreshTokens(refresh, api);
  if (outcome.kind === "refreshed") {
    return {
      access: outcome.tokens.access,
      refresh: outcome.tokens.refresh,
      cookies: sessionSetCookies(outcome.tokens, secure),
      renewed: outcome.tokens,
      rejected: false,
    };
  }
  if (outcome.kind === "rejected") return { ...base, access: null, rejected: true };
  return base;
}

/** Devolve a resposta com os `Set-Cookie` da renovação **antes** dos da própria resposta. */
export function withLeadingCookies(response: Response, cookies: readonly string[]): Response {
  if (cookies.length === 0) return response;
  const headers = new Headers();
  for (const cookie of cookies) headers.append("Set-Cookie", cookie);
  response.headers.forEach((value, name) => {
    if (name.toLowerCase() !== "set-cookie") headers.append(name, value);
  });
  for (const cookie of response.headers.getSetCookie()) headers.append("Set-Cookie", cookie);
  return new Response(response.body, {
    status: response.status,
    statusText: response.statusText,
    headers,
  });
}
