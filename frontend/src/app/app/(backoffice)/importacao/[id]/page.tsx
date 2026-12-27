import { AlertTriangle, CheckCircle2, Download, XCircle } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { ImportJobActions, ImportProgress } from "@/components/imports/imports";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Field } from "@/components/ui/field";
import { FilterBar } from "@/components/ui/filter-bar";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { formatDate, formatDateTime, formatMoney } from "@/lib/format";
import {
  fieldLabel,
  IMPORT_KINDS,
  importFileUrl,
  jobStatus,
  ROW_FILTERS,
  ROW_PAGE_SIZE,
  rowStatus,
} from "@/lib/imports";
import { isUuid, param, queryString, type SearchParams } from "@/lib/server/params";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Relatório da importação" };

type ImportJob = components["schemas"]["ImportJob"];
type ImportRowPage = components["schemas"]["ImportRowPage"];

function defaultFilter(job: ImportJob): string {
  if (job.status === "completed" || job.status === "failed")
    return job.failed_rows ? "failed" : "imported";
  return job.invalid_rows ? "invalid" : "all";
}

/** T-181: prévia, relatório de rejeições por linha e confirmação do lote (HU-IMP-001). */
export default async function ImportJobPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<SearchParams>;
}) {
  const [{ id }, query, access] = await Promise.all([params, searchParams, getTenantAccess()]);
  requireModule(access, "imports");
  if (!isUuid(id)) notFound();
  // A permissão depende do tipo do lote; a API nega antes de devolver qualquer dado.
  const job = await loadOrRedirect<ImportJob>(`imports/jobs/${id}/`);
  const kind = IMPORT_KINDS[job.kind];
  requirePermission(access, kind.permission);
  const statusParam = param(query, "status", 12);
  const status = ROW_FILTERS.some((f) => f.value === statusParam)
    ? statusParam
    : defaultFilter(job);
  const page = Math.max(1, Number.parseInt(param(query, "page", 6), 10) || 1);
  const rows = await loadOrRedirect<ImportRowPage>(
    `imports/jobs/${id}/rows/${queryString({ status: status === "all" ? "" : status, page: String(page) })}`,
  );
  const label = jobStatus(job.status);
  const rejected = job.invalid_rows + job.failed_rows;
  const pages = Math.max(1, Math.ceil(rows.count / ROW_PAGE_SIZE));
  const pageHref = (target: number) =>
    `/app/importacao/${id}${queryString({ status, page: String(target) })}`;

  return (
    <>
      <PageHeader
        title={job.file_name}
        description={`Origem: ${job.source_system} · ${job.total_rows} linha(s) · enviado em ${formatDateTime(job.created_at)}`}
        breadcrumbs={[kind.parent, { label: "Relatório" }]}
        actions={<ImportJobActions job={job} />}
      />
      <div className="flex flex-col gap-6">
        {job.status === "importing" ? <ImportProgress /> : null}
        {job.status === "failed" ? (
          <InlineAlert tone="danger" title="A importação foi interrompida">
            As linhas marcadas como importadas foram gravadas. Envie novamente o arquivo:{" "}
            {kind.resend}
          </InlineAlert>
        ) : null}
        <Card>
          <CardContent className="flex flex-col gap-4 pt-6">
            <div className="flex flex-wrap items-center gap-x-6 gap-y-2 text-sm">
              <StatusBadge tone={label.tone}>{label.label}</StatusBadge>
              {job.status === "completed" || job.status === "failed" ? (
                <>
                  <span className="inline-flex items-center gap-1">
                    <CheckCircle2 aria-hidden="true" className="text-success size-4" />
                    {job.imported_rows} importada(s)
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <XCircle aria-hidden="true" className="text-danger size-4" />
                    {job.failed_rows} com falha na gravação
                  </span>
                </>
              ) : null}
              <span className="inline-flex items-center gap-1">
                <CheckCircle2 aria-hidden="true" className="text-success size-4" />
                {job.valid_rows} válida(s)
              </span>
              <span className="inline-flex items-center gap-1">
                <AlertTriangle aria-hidden="true" className="text-warning size-4" />
                {job.warning_rows} com aviso
              </span>
              <span className="inline-flex items-center gap-1">
                <XCircle aria-hidden="true" className="text-danger size-4" />
                {job.invalid_rows} rejeitada(s)
              </span>
            </div>
            {rejected > 0 && !job.purged_at ? (
              <div>
                <Button variant="secondary" asChild>
                  <a href={importFileUrl(`jobs/${id}/rejections`)} download>
                    <Download aria-hidden="true" />
                    Baixar rejeitadas com motivo (.xlsx)
                  </a>
                </Button>
              </div>
            ) : null}
            {job.purged_at ? (
              <p className="text-text-muted text-sm">
                O conteúdo das linhas foi apagado em {formatDate(job.purged_at)} (guarda mínima de
                dados pessoais). O resumo e os problemas continuam disponíveis.
              </p>
            ) : null}
          </CardContent>
        </Card>
        <FilterBar clearHref={`/app/importacao/${id}`}>
          <Field id="filter-row-status" label="Linhas" className="sm:w-56">
            {(control) => (
              <Select key={status} {...control} name="status" defaultValue={status}>
                {ROW_FILTERS.map((f) => (
                  <option key={f.value} value={f.value}>
                    {f.label}
                  </option>
                ))}
              </Select>
            )}
          </Field>
        </FilterBar>
        {rows.results.length === 0 ? (
          <EmptyState
            icon={CheckCircle2}
            title="Nenhuma linha nesta situação"
            description="Escolha outra situação no filtro."
          />
        ) : (
          <Table caption="Linhas da planilha">
            <THead>
              <tr>
                <Th>Linha</Th>
                <Th>Situação</Th>
                <Th>Aluno</Th>
                <Th>Problemas</Th>
              </tr>
            </THead>
            <TBody>
              {rows.results.map((row) => {
                const rowLabel = rowStatus(row.status);
                return (
                  <tr key={row.row_number}>
                    <Td>{row.row_number}</Td>
                    <Td>
                      <StatusBadge tone={rowLabel.tone}>{rowLabel.label}</StatusBadge>
                    </Td>
                    <Td>
                      {row.preview ? (
                        <>
                          {row.preview.student_name || "—"}
                          {row.preview.description ? (
                            <span className="block text-xs">
                              {row.preview.description}
                              {row.preview.amount ? ` · ${formatMoney(row.preview.amount)}` : ""}
                              {row.preview.due_date
                                ? ` · vencimento ${formatDate(row.preview.due_date)}`
                                : ""}
                            </span>
                          ) : null}
                          <span className="text-text-muted block text-xs">
                            {[
                              row.preview.unit_code,
                              row.preview.birth_date ? formatDate(row.preview.birth_date) : "",
                              row.preview.guardians.length
                                ? `Resp.: ${row.preview.guardians.join(", ")}`
                                : "",
                            ]
                              .filter(Boolean)
                              .join(" · ")}
                          </span>
                        </>
                      ) : (
                        "—"
                      )}
                    </Td>
                    <Td>
                      {row.issues.length === 0 ? (
                        <span className="text-text-muted">—</span>
                      ) : (
                        <ul className="flex flex-col gap-1">
                          {row.issues.map((issue, index) => (
                            <li key={index} className="flex items-start gap-1">
                              {issue.severity === "error" ? (
                                <XCircle
                                  aria-label="Erro"
                                  className="text-danger mt-0.5 size-4 shrink-0"
                                />
                              ) : (
                                <AlertTriangle
                                  aria-label="Aviso"
                                  className="text-warning mt-0.5 size-4 shrink-0"
                                />
                              )}
                              <span>
                                <span className="font-medium">{fieldLabel(issue.field)}:</span>{" "}
                                {issue.message}
                              </span>
                            </li>
                          ))}
                        </ul>
                      )}
                    </Td>
                  </tr>
                );
              })}
            </TBody>
          </Table>
        )}
        {pages > 1 ? (
          <nav aria-label="Páginas" className="flex items-center justify-between text-sm">
            <span className="text-text-muted">
              Página {page} de {pages} · {rows.count} linha(s)
            </span>
            <span className="inline-flex gap-2">
              {page > 1 ? (
                <Button variant="secondary" size="sm" asChild>
                  <Link href={pageHref(page - 1)}>Anterior</Link>
                </Button>
              ) : null}
              {page < pages ? (
                <Button variant="secondary" size="sm" asChild>
                  <Link href={pageHref(page + 1)}>Próxima</Link>
                </Button>
              ) : null}
            </span>
          </nav>
        ) : null}
      </div>
    </>
  );
}
