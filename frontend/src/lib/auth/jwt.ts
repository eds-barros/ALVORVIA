/**
 * Leitura do `exp` do access token **sem verificar a assinatura**.
 *
 * Serve apenas para decidir quando renovar a sessão antes de chamar a API. A validação do
 * token (assinatura, `aud`, `iss`, `tid`, revogação) é sempre do backend (ADR-0023).
 */
export const REFRESH_SKEW_SECONDS = 30;

function decodeBase64Url(segment: string): string | null {
  if (!/^[A-Za-z0-9_-]+$/.test(segment)) return null;
  const base64 = segment.replace(/-/g, "+").replace(/_/g, "/");
  const padded = base64 + "=".repeat((4 - (base64.length % 4)) % 4);
  try {
    return atob(padded);
  } catch {
    return null;
  }
}

export function jwtExpiry(token: string): number | null {
  const parts = token.split(".");
  if (parts.length !== 3 || !parts[1]) return null;
  const json = decodeBase64Url(parts[1]);
  if (json === null) return null;
  try {
    const payload: unknown = JSON.parse(json);
    if (typeof payload !== "object" || payload === null) return null;
    const exp = (payload as Record<string, unknown>).exp;
    return typeof exp === "number" && Number.isFinite(exp) ? exp : null;
  } catch {
    return null;
  }
}

/** O access token existe e ainda vale por mais que a margem de renovação? */
export function isAccessTokenFresh(
  token: string | null,
  nowSeconds: number = Date.now() / 1000,
): boolean {
  if (!token) return false;
  const exp = jwtExpiry(token);
  return exp !== null && exp - REFRESH_SKEW_SECONDS > nowSeconds;
}
