/**
 * Cookies de sessão do BFF (ADR-0011 e ADR-0023).
 *
 * Os tokens ficam em cookies `httpOnly`, `Secure` e `SameSite=Lax`. Com `Secure`, usamos o
 * prefixo `__Host-`, que obriga `Path=/` e proíbe `Domain`: o cookie de um tenant nunca é
 * enviado ao subdomínio de outro tenant.
 *
 * - `alv_at`: access token (vida do JWT, 15 min);
 * - `alv_rt`: refresh token (12 h, rotacionado a cada uso);
 * - `alv_pa`: token de pré-autenticação entre as etapas do login (5 min, uso único).
 *
 * Nenhum desses valores chega ao JavaScript do navegador.
 */
export interface CookieOptions {
  httpOnly: true;
  secure: boolean;
  sameSite: "lax";
  path: "/";
  maxAge: number;
}

export interface SessionCookieNames {
  access: string;
  refresh: string;
  preauth: string;
}

/** Vida máxima dos cookies; o backend continua sendo a autoridade sobre a expiração do JWT. */
export const ACCESS_COOKIE_MAX_AGE_SECONDS = 15 * 60;
export const REFRESH_COOKIE_MAX_AGE_SECONDS = 12 * 60 * 60;
export const PREAUTH_COOKIE_MAX_AGE_SECONDS = 5 * 60;

export function sessionCookieNames(secure: boolean): SessionCookieNames {
  const prefix = secure ? "__Host-" : "";
  return { access: `${prefix}alv_at`, refresh: `${prefix}alv_rt`, preauth: `${prefix}alv_pa` };
}

export function sessionCookieOptions(secure: boolean, maxAge: number): CookieOptions {
  return { httpOnly: true, secure, sameSite: "lax", path: "/", maxAge };
}

/** Opções para apagar o cookie (mesmos atributos, validade zero). */
export function expiredCookieOptions(secure: boolean): CookieOptions {
  return sessionCookieOptions(secure, 0);
}

const COOKIE_VALUE = /^[A-Za-z0-9._~+/=:-]*$/;

/** Serializa um `Set-Cookie`. Valores fora do alfabeto de tokens são recusados. */
export function serializeCookie(name: string, value: string, options: CookieOptions): string {
  if (!COOKIE_VALUE.test(value)) throw new Error("Valor de cookie inválido.");
  const parts = [
    `${name}=${value}`,
    `Path=${options.path}`,
    `Max-Age=${options.maxAge}`,
    "HttpOnly",
    "SameSite=Lax",
  ];
  if (options.secure) parts.push("Secure");
  return parts.join("; ");
}

export interface IssuedTokens {
  access: string;
  refresh: string;
  /** Segundos até a expiração do access token, informados pela API. */
  accessExpiresIn: number;
}

/** `Set-Cookie` de uma sessão emitida: grava access e refresh e descarta a pré-autenticação. */
export function sessionSetCookies(tokens: IssuedTokens, secure: boolean): string[] {
  const names = sessionCookieNames(secure);
  const accessMaxAge = Math.max(
    1,
    Math.min(
      tokens.accessExpiresIn || ACCESS_COOKIE_MAX_AGE_SECONDS,
      ACCESS_COOKIE_MAX_AGE_SECONDS,
    ),
  );
  return [
    serializeCookie(names.access, tokens.access, sessionCookieOptions(secure, accessMaxAge)),
    serializeCookie(
      names.refresh,
      tokens.refresh,
      sessionCookieOptions(secure, REFRESH_COOKIE_MAX_AGE_SECONDS),
    ),
    serializeCookie(names.preauth, "", expiredCookieOptions(secure)),
  ];
}

export function preauthSetCookie(token: string, secure: boolean): string {
  return serializeCookie(
    sessionCookieNames(secure).preauth,
    token,
    sessionCookieOptions(secure, PREAUTH_COOKIE_MAX_AGE_SECONDS),
  );
}

/** `Set-Cookie` que apagam todos os cookies de sessão. */
export function clearSessionCookies(secure: boolean): string[] {
  const names = sessionCookieNames(secure);
  const expired = expiredCookieOptions(secure);
  return [names.access, names.refresh, names.preauth].map((name) =>
    serializeCookie(name, "", expired),
  );
}

/** Lê um cookie do cabeçalho `Cookie` sem depender de APIs do Next (facilita os testes). */
export function readCookie(headers: Headers, name: string): string | null {
  const raw = headers.get("cookie");
  if (!raw) return null;
  for (const part of raw.split(";")) {
    const index = part.indexOf("=");
    if (index === -1) continue;
    if (part.slice(0, index).trim() === name) {
      const value = part.slice(index + 1).trim();
      try {
        return decodeURIComponent(value);
      } catch {
        return null;
      }
    }
  }
  return null;
}

/** Substitui ou remove cookies no cabeçalho `Cookie` (usado para repassar tokens renovados). */
export function withCookies(raw: string | null, updates: Record<string, string | null>): string {
  const kept = (raw ?? "")
    .split(";")
    .map((part) => part.trim())
    .filter((part) => {
      if (!part) return false;
      const name = part.slice(0, part.indexOf("=") === -1 ? undefined : part.indexOf("="));
      return !(name in updates);
    });
  for (const [name, value] of Object.entries(updates)) {
    if (value !== null) kept.push(`${name}=${value}`);
  }
  return kept.join("; ");
}
