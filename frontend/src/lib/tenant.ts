/**
 * Resolução do contexto a partir do host (arquitetura de informação §1 e multi-tenancy §2).
 *
 * - `<slug>.<domínio base>` → backoffice/portal do tenant;
 * - host do console → Console da Plataforma;
 * - qualquer outro host → desconhecido (404). Domínio próprio do tenant exige consulta
 *   à API de domínios, prevista para o ciclo C1B (DT-08).
 */
export type HostContext =
  | { kind: "tenant"; host: string; slug: string }
  | { kind: "console"; host: string }
  | { kind: "unknown"; host: string };

export interface HostSettings {
  baseDomain: string;
  consoleHost: string;
}

/** Mesma regra do backend (`apps.platform.models.slug_validator`). */
const SLUG_PATTERN = /^[a-z][a-z0-9]{2,39}$/;

/** Subdomínios reservados que nunca representam um tenant. */
export const RESERVED_SUBDOMAINS: ReadonlySet<string> = new Set([
  "www",
  "api",
  "app",
  "console",
  "admin",
  "static",
  "assets",
  "cdn",
  "docs",
  "mail",
  "status",
]);

/** Normaliza o cabeçalho Host: minúsculas, sem porta e sem ponto final. */
export function normalizeHost(rawHost: string | null | undefined): string {
  if (!rawHost) return "";
  let host = rawHost.trim().toLowerCase();
  if (host.startsWith("[")) return ""; // IPv6 literal não é aceito como host de tenant
  const colon = host.indexOf(":");
  if (colon !== -1) host = host.slice(0, colon);
  if (host.endsWith(".")) host = host.slice(0, -1);
  return host;
}

export function isValidSlug(slug: string): boolean {
  return SLUG_PATTERN.test(slug) && !RESERVED_SUBDOMAINS.has(slug);
}

export function resolveHost(
  rawHost: string | null | undefined,
  settings: HostSettings,
): HostContext {
  const host = normalizeHost(rawHost);
  if (!host) return { kind: "unknown", host };
  if (host === settings.consoleHost) return { kind: "console", host };

  const suffix = `.${settings.baseDomain}`;
  if (host.endsWith(suffix)) {
    const slug = host.slice(0, -suffix.length);
    // Apenas um nível de subdomínio: "a.b.alvorvia.com.br" é rejeitado.
    if (!slug.includes(".") && isValidSlug(slug)) {
      return { kind: "tenant", host, slug };
    }
  }
  return { kind: "unknown", host };
}
