/**
 * Proteção contra CSRF nas rotas do BFF.
 *
 * `SameSite=Lax` já impede o envio do cookie em POST entre sites. Como defesa em
 * profundidade, métodos que alteram estado exigem que `Origin` (ou, na falta dele,
 * `Sec-Fetch-Site`) indique a mesma origem.
 */
const SAFE_METHODS: ReadonlySet<string> = new Set(["GET", "HEAD", "OPTIONS"]);

export function isSafeMethod(method: string): boolean {
  return SAFE_METHODS.has(method.toUpperCase());
}

export function isSameOriginRequest(headers: Headers, expectedHost: string): boolean {
  const origin = headers.get("origin");
  if (origin) {
    try {
      return new URL(origin).host.toLowerCase() === expectedHost.toLowerCase();
    } catch {
      return false;
    }
  }
  return headers.get("sec-fetch-site") === "same-origin";
}
