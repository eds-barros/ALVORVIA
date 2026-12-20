import "server-only";

import { redirect } from "next/navigation";
import { cache } from "react";

import type { components } from "@/lib/api/schema";
import { serverApiGet, type ServerApiResult } from "@/lib/server/api";

export type TenantAccess = components["schemas"]["Me"];
export type PlatformAccess = components["schemas"]["PlatformMe"];
export type SessionInfo = components["schemas"]["Session"];

/** Erros que levam ao login: sessão ausente, expirada ou revogada. */
function handleFailure(result: Extract<ServerApiResult<unknown>, { ok: false }>): never {
  if (result.status === 401) redirect("/login");
  if (result.status === 404) redirect("/nao-encontrado");
  if (result.status === 503 || result.status >= 500) {
    throw new Error("Serviço indisponível ao carregar a sessão.");
  }
  redirect("/sem-permissao");
}

/** Perfis, permissões e módulos do usuário na instituição (uma chamada por requisição). */
export const getTenantAccess = cache(async (): Promise<TenantAccess> => {
  const result = await serverApiGet<TenantAccess>("access/me/");
  if (!result.ok) handleFailure(result);
  return result.data;
});

/** Permissões da equipe da plataforma no Console. */
export const getPlatformAccess = cache(async (): Promise<PlatformAccess> => {
  const result = await serverApiGet<PlatformAccess>("platform/me/");
  if (!result.ok) handleFailure(result);
  return result.data;
});

/** Resumo da sessão (MFA ativo, contexto, métodos de autenticação). */
export const getSessionInfo = cache(async (): Promise<SessionInfo> => {
  const result = await serverApiGet<SessionInfo>("auth/session/");
  if (!result.ok) handleFailure(result);
  return result.data;
});

/** Interrompe a página com "sem permissão" quando falta a permissão exigida. */
export function requirePermission(
  access: { permissions: readonly string[] },
  permission: string,
): void {
  if (!access.permissions.includes(permission)) redirect("/sem-permissao");
}

/** Interrompe a página com "módulo indisponível" quando o módulo não está contratado. */
export function requireModule(access: { modules: readonly string[] }, module: string): void {
  if (!access.modules.includes(module)) redirect("/modulo-indisponivel");
}

/** Carrega um recurso da API para a página; erros de sessão e permissão redirecionam. */
export async function loadOrRedirect<T>(path: string): Promise<T> {
  const result = await serverApiGet<T>(path);
  if (!result.ok) handleFailure(result);
  return result.data;
}
