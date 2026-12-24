import type { HostContext } from "@/lib/tenant";

/**
 * Regras de acesso às áreas por tipo de host (arquitetura de informação §1).
 */
export const PUBLIC_PATHS: readonly string[] = [
  "/login",
  "/esqueci-senha",
  "/redefinir-senha",
  "/convite",
  "/sem-permissao",
  "/modulo-indisponivel",
  "/pre-matricula",
];

const TENANT_AREAS = ["/app", "/portal"] as const;
/** Páginas sem login que só existem no endereço da instituição. */
const TENANT_PUBLIC = ["/pre-matricula"] as const;
const CONSOLE_AREAS = ["/console"] as const;

function startsWithSegment(pathname: string, prefix: string): boolean {
  return pathname === prefix || pathname.startsWith(`${prefix}/`);
}

export function isPublicPath(pathname: string): boolean {
  return PUBLIC_PATHS.some((p) => startsWithSegment(pathname, p));
}

export function isProtectedPath(pathname: string): boolean {
  return [...TENANT_AREAS, ...CONSOLE_AREAS].some((p) => startsWithSegment(pathname, p));
}

/** Área permitida para o host? Console não serve rotas de tenant e vice-versa. */
export function isAreaAllowed(context: HostContext, pathname: string): boolean {
  if (context.kind === "unknown") return false;
  const forbidden =
    context.kind === "console" ? [...TENANT_AREAS, ...TENANT_PUBLIC] : CONSOLE_AREAS;
  return !forbidden.some((p) => startsWithSegment(pathname, p));
}

export function homePathFor(context: HostContext): "/app" | "/console" {
  return context.kind === "console" ? "/console" : "/app";
}

/**
 * Valida o destino pós-login (`?next=`): somente caminho relativo da própria aplicação,
 * evitando redirecionamento aberto (`//evil.com`, `/\evil.com`, `https://...`).
 */
export function safeNextPath(candidate: string | null | undefined, fallback: string): string {
  if (!candidate || !candidate.startsWith("/") || candidate.startsWith("//")) return fallback;
  if (candidate.includes("\\") || /[\u0000-\u001f]/.test(candidate)) return fallback;
  return candidate;
}
