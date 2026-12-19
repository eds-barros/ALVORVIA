import { Download, History } from "lucide-react";

import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { Field } from "@/components/ui/field";
import { FilterBar } from "@/components/ui/filter-bar";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { formatDateTime } from "@/lib/format";
import {
  ACTOR_TYPES,
  AUDIT_ACTIONS,
  AUDIT_OUTCOMES,
  auditActionLabel,
  auditOutcome,
} from "@/lib/labels";

export type AuditPage = components["schemas"]["PaginatedAuditEntryList"];

export interface AuditFilters {
  from: string;
  to: string;
  action: string;
  outcome: string;
  entity_type: string;
  actor_id: string;
}

export const AUDIT_FILTER_NAMES = [
  "from",
  "to",
  "action",
  "outcome",
  "entity_type",
  "actor_id",
] as const satisfies readonly (keyof AuditFilters)[];

/** Extrai o `cursor` da URL `next`/`previous` devolvida pela API. */
export function cursorOf(url: string | null | undefined): string | null {
  if (!url) return null;
  try {
    return new URL(url).searchParams.get("cursor");
  } catch {
    return null;
  }
}

function pageHref(basePath: string, filters: AuditFilters, cursor: string): string {
  const query = new URLSearchParams();
  for (const name of AUDIT_FILTER_NAMES) if (filters[name]) query.set(name, filters[name]);
  query.set("cursor", cursor);
  return `${basePath}?${query.toString()}`;
}

function shortId(value: string | null | undefined): string {
  return value ? value.slice(0, 8) : "—";
}

/**
 * Consulta da trilha de auditoria (T-175, HU-AUD-001), usada no backoffice e no Console.
 * Paginação por cursor; o período padrão é de 30 dias e o máximo, de 366 (definidos na API).
 */
export function AuditTrail({
  page,
  filters,
  basePath,
  exportHref,
}: {
  page: AuditPage;
  filters: AuditFilters;
  basePath: string;
  /** Link de exportação CSV (somente com a permissão de exportar). */
  exportHref: string | null;
}) {
  const next = cursorOf(page.next);
  const previous = cursorOf(page.previous);

  return (
    <div className="flex flex-col gap-4">
      <FilterBar clearHref={basePath}>
        <Field id="from" label="De" optional>
          {(control) => <Input {...control} name="from" type="date" defaultValue={filters.from} />}
        </Field>
        <Field id="to" label="Até" optional>
          {(control) => <Input {...control} name="to" type="date" defaultValue={filters.to} />}
        </Field>
        <Field id="action" label="Ação" optional className="sm:w-56">
          {(control) => (
            <Select {...control} name="action" defaultValue={filters.action}>
              <option value="">Todas</option>
              {AUDIT_ACTIONS.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field id="outcome" label="Resultado" optional className="sm:w-40">
          {(control) => (
            <Select {...control} name="outcome" defaultValue={filters.outcome}>
              <option value="">Todos</option>
              {AUDIT_OUTCOMES.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field id="entity_type" label="Entidade" hint="Ex.: identity.User" optional>
          {(control) => (
            <Input {...control} name="entity_type" defaultValue={filters.entity_type} />
          )}
        </Field>
        <Field id="actor_id" label="Identificador do autor" optional>
          {(control) => <Input {...control} name="actor_id" defaultValue={filters.actor_id} />}
        </Field>
      </FilterBar>

      {exportHref ? (
        <Button asChild variant="secondary" className="self-end">
          <a href={exportHref} download>
            <Download aria-hidden="true" />
            Exportar CSV
          </a>
        </Button>
      ) : null}

      {page.results.length === 0 ? (
        <EmptyState
          icon={History}
          title="Nenhum registro no período"
          description="Amplie o período ou ajuste os filtros."
        />
      ) : (
        <Table caption="Registros da trilha de auditoria">
          <THead>
            <tr>
              <Th>Quando</Th>
              <Th>Autor</Th>
              <Th>Ação</Th>
              <Th>Resultado</Th>
              <Th>Entidade</Th>
              <Th>Detalhes</Th>
            </tr>
          </THead>
          <TBody>
            {page.results.map((entry) => {
              const outcome = auditOutcome(entry.outcome ?? "success");
              return (
                <tr key={`${entry.id}-${entry.occurred_at}`}>
                  <Td className="whitespace-nowrap">{formatDateTime(entry.occurred_at)}</Td>
                  <Td>
                    {ACTOR_TYPES[entry.actor_type] ?? entry.actor_type}
                    <span className="text-text-muted block font-mono text-xs">
                      {shortId(entry.actor_id)}
                      {entry.active_role ? ` · ${entry.active_role}` : ""}
                    </span>
                  </Td>
                  <Td>{auditActionLabel(entry.action)}</Td>
                  <Td>
                    <StatusBadge tone={outcome.tone}>{outcome.label}</StatusBadge>
                  </Td>
                  <Td>
                    {entry.entity_type || "—"}
                    <span className="text-text-muted block font-mono text-xs">
                      {shortId(entry.entity_id)}
                    </span>
                  </Td>
                  <Td>
                    <details>
                      <summary className="cursor-pointer text-sm">Ver</summary>
                      <dl className="mt-2 grid gap-1 text-xs">
                        {entry.reason ? (
                          <>
                            <dt className="text-text-muted">Motivo</dt>
                            <dd>{entry.reason}</dd>
                          </>
                        ) : null}
                        <dt className="text-text-muted">IP</dt>
                        <dd>{entry.ip_address ?? "—"}</dd>
                        <dt className="text-text-muted">Requisição</dt>
                        <dd className="font-mono">{entry.request_id || "—"}</dd>
                        {entry.changes ? (
                          <>
                            <dt className="text-text-muted">Alterações</dt>
                            <dd>
                              <pre className="bg-surface-muted max-w-md overflow-x-auto rounded-sm p-2">
                                {JSON.stringify(entry.changes, null, 2)}
                              </pre>
                            </dd>
                          </>
                        ) : null}
                        {entry.fields_viewed && entry.fields_viewed.length > 0 ? (
                          <>
                            <dt className="text-text-muted">Campos consultados</dt>
                            <dd>{entry.fields_viewed.join(", ")}</dd>
                          </>
                        ) : null}
                      </dl>
                    </details>
                  </Td>
                </tr>
              );
            })}
          </TBody>
        </Table>
      )}

      {previous || next ? (
        <nav aria-label="Paginação" className="flex justify-between gap-2">
          {previous ? (
            <Button asChild variant="secondary">
              <a href={pageHref(basePath, filters, previous)}>Mais recentes</a>
            </Button>
          ) : (
            <span />
          )}
          {next ? (
            <Button asChild variant="secondary">
              <a href={pageHref(basePath, filters, next)}>Mais antigos</a>
            </Button>
          ) : null}
        </nav>
      ) : null}
    </div>
  );
}
