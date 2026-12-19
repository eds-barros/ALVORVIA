/**
 * Renovação da sessão pelo BFF (ADR-0023): troca o refresh token por um novo par.
 *
 * O refresh é rotacionado e o anterior vai para a blacklist. Se duas requisições do mesmo
 * navegador renovarem ao mesmo tempo, a segunda seria recusada e derrubaria a sessão. Por
 * isso as renovações do mesmo refresh token são unificadas no processo (single-flight) por
 * alguns segundos. Entre instâncias diferentes do BFF, o chamador não apaga os cookies quando
 * a renovação é recusada em requisições de API: a resposta irmã já pode ter gravado o par novo.
 */
import { callApi, type ApiCallContext } from "@/lib/auth/api";
import type { IssuedTokens } from "@/lib/session";

export type RefreshOutcome =
  { kind: "refreshed"; tokens: IssuedTokens } | { kind: "rejected" } | { kind: "unavailable" };

const INFLIGHT_TTL_MS = 10_000;
const inflight = new Map<string, { expiresAt: number; promise: Promise<RefreshOutcome> }>();

export function parseIssuedTokens(body: unknown): IssuedTokens | null {
  if (typeof body !== "object" || body === null) return null;
  const candidate = body as Record<string, unknown>;
  const { access, refresh } = candidate;
  if (typeof access !== "string" || typeof refresh !== "string") return null;
  const expiresIn = candidate.access_expires_in;
  return {
    access,
    refresh,
    accessExpiresIn: typeof expiresIn === "number" && expiresIn > 0 ? expiresIn : 0,
  };
}

async function doRefresh(refresh: string, context: ApiCallContext): Promise<RefreshOutcome> {
  const result = await callApi("POST", "auth/refresh/", { refresh }, context);
  if (result.kind === "unavailable") return { kind: "unavailable" };
  if (result.status >= 500 || result.status === 429) return { kind: "unavailable" };
  if (result.status !== 200) return { kind: "rejected" };
  const tokens = parseIssuedTokens(result.body);
  return tokens ? { kind: "refreshed", tokens } : { kind: "unavailable" };
}

export function refreshTokens(refresh: string, context: ApiCallContext): Promise<RefreshOutcome> {
  const now = Date.now();
  for (const [key, entry] of inflight) {
    if (entry.expiresAt <= now) inflight.delete(key);
  }
  const key = `${context.tenantSlug ?? "-"}|${refresh}`;
  const existing = inflight.get(key);
  if (existing) return existing.promise;
  const promise = doRefresh(refresh, context);
  inflight.set(key, { expiresAt: now + INFLIGHT_TTL_MS, promise });
  return promise;
}

/** Somente para testes. */
export function resetRefreshCache(): void {
  inflight.clear();
}
