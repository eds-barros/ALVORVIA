import "server-only";

import type { AuditFilters, AuditPage } from "@/components/audit/audit-trail";
import { AUDIT_FILTER_NAMES } from "@/components/audit/audit-trail";
import { serverApiGet } from "@/lib/server/api";
import { isUuid, param, queryString, type SearchParams } from "@/lib/server/params";

export type AuditLoad =
  | { ok: true; page: AuditPage; filters: AuditFilters; query: string }
  | { ok: false; status: number; message: string; filters: AuditFilters };

export function readAuditFilters(params: SearchParams): AuditFilters {
  const filters = Object.fromEntries(
    AUDIT_FILTER_NAMES.map((name) => [name, param(params, name, 120)]),
  ) as unknown as AuditFilters;
  if (filters.actor_id && !isUuid(filters.actor_id)) filters.actor_id = "";
  return filters;
}

/** Carrega uma página da trilha; erros de filtro (período inválido) viram mensagem na tela. */
export async function loadAudit(apiPath: string, params: SearchParams): Promise<AuditLoad> {
  const filters = readAuditFilters(params);
  const query = queryString({ ...filters });
  const cursor = param(params, "cursor", 500);
  const pageQuery = queryString({ ...filters, cursor });
  const result = await serverApiGet<AuditPage>(`${apiPath}${pageQuery}`);
  if (result.ok) return { ok: true, page: result.data, filters, query };
  const message =
    result.code === "invalid_period"
      ? "Período inválido: a data inicial deve ser anterior à final, com no máximo 366 dias."
      : result.code === "validation_error"
        ? "Verifique os filtros informados."
        : "Não foi possível carregar a trilha de auditoria.";
  return { ok: false, status: result.status, message, filters };
}
