import { MessageSquareWarning, Tags } from "lucide-react";
import Link from "next/link";
import { notFound } from "next/navigation";
import type { ReactNode } from "react";

import { PageHeader } from "@/components/layout/page-header";
import { OccurrenceActions } from "@/components/pedagogical/occurrence-actions";
import { OccurrenceDialog } from "@/components/pedagogical/occurrence-form";
import { OccurrenceTable } from "@/components/pedagogical/occurrence-table";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterBar } from "@/components/ui/filter-bar";
import { Input } from "@/components/ui/input";
import { Pagination } from "@/components/ui/pagination";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { formatDate, formatDateTime, todayIso } from "@/lib/format";
import {
  MANAGE_OCCURRENCES,
  measureText,
  OCCURRENCE_FILTERS,
  OCCURRENCE_TYPES,
  OCCURRENCES,
  occurrenceStatus,
  REGISTER_OCCURRENCE,
  severityLabel,
  type OccurrenceDetail,
  type OccurrencePage,
  type OccurrenceType,
} from "@/lib/occurrences";
import {
  isUuid,
  PAGE_SIZE,
  pageParam,
  pageQuery,
  param,
  type SearchParams,
} from "@/lib/server/params";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

async function requireAccess() {
  const access = await getTenantAccess();
  requireModule(access, "academic");
  requirePermission(access, REGISTER_OCCURRENCE);
  return access;
}

const loadTypes = () => loadOrRedirect<OccurrenceType[]>("pedagogical/occurrence-types/");

/** Lista das ocorrências ao alcance de quem lê, na área da gestão ou do professor. */
export async function OccurrenceListPage({
  searchParams,
  base,
}: {
  searchParams: Promise<SearchParams>;
  base: string;
}) {
  const [access, params] = await Promise.all([requireAccess(), searchParams]);
  const canManage = access.permissions.includes(MANAGE_OCCURRENCES);
  const [status, type] = [param(params, "status", 20), param(params, "type", 40)];
  const filters = {
    q: param(params, "q"),
    status: OCCURRENCE_FILTERS.some((f) => f.value === status) ? status : "",
    type: isUuid(type) ? type : "",
  };
  const page = pageParam(params);
  const [data, types] = await Promise.all([
    loadOrRedirect<OccurrencePage>(`pedagogical/occurrences/${pageQuery(filters, page)}`),
    loadTypes(),
  ]);
  const isFiltered = Object.values(filters).some(Boolean);
  return (
    <>
      <PageHeader
        title="Ocorrências"
        description={
          canManage
            ? "Registros das unidades do seu perfil. A família só vê o que for comunicado."
            : "Registros feitos por você. A Direção e a Orientação analisam e falam com a família."
        }
        actions={
          <>
            {canManage && base === OCCURRENCES ? (
              <Button asChild variant="secondary">
                <Link href={OCCURRENCE_TYPES}>
                  <Tags aria-hidden="true" />
                  Tipos
                </Link>
              </Button>
            ) : null}
            <OccurrenceDialog types={types} today={todayIso()} canManage={canManage} />
          </>
        }
      />
      <FilterBar clearHref={base}>
        <label className="flex flex-col gap-1 text-sm sm:w-64">
          <span className="font-medium">Aluno (nome ou RA)</span>
          <Input name="q" defaultValue={filters.q} maxLength={120} autoComplete="off" />
        </label>
        <label className="flex flex-col gap-1 text-sm sm:w-52">
          <span className="font-medium">Situação</span>
          <Select name="status" defaultValue={filters.status}>
            <option value="">Todas</option>
            {OCCURRENCE_FILTERS.map((f) => (
              <option key={f.value} value={f.value}>
                {f.label}
              </option>
            ))}
          </Select>
        </label>
        <label className="flex flex-col gap-1 text-sm sm:w-52">
          <span className="font-medium">Tipo</span>
          <Select name="type" defaultValue={filters.type}>
            <option value="">Todos</option>
            {types.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </Select>
        </label>
      </FilterBar>
      {data.count === 0 ? (
        <EmptyState
          icon={MessageSquareWarning}
          title={isFiltered ? "Nenhuma ocorrência com estes filtros" : "Nenhuma ocorrência"}
          description={
            isFiltered
              ? "Mude ou limpe os filtros."
              : "Os registros aparecem aqui, do mais recente."
          }
        />
      ) : (
        <>
          <OccurrenceTable items={data.results} base={base} />
          <Pagination
            page={page}
            pageSize={PAGE_SIZE}
            total={data.count}
            href={(n) => `${base}${pageQuery(filters, n)}`}
          />
        </>
      )}
    </>
  );
}

function Facts({ items }: { items: { label: string; value: ReactNode }[] }) {
  return (
    <dl className="grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-3">
      {items.map((f) => (
        <div key={f.label}>
          <dt className="text-text-muted">{f.label}</dt>
          <dd className="break-words">{f.value}</dd>
        </div>
      ))}
    </dl>
  );
}

const TEXT = "text-sm break-words whitespace-pre-line";

/** Uma ocorrência: relato interno, comunicação à família e ciência. */
export async function OccurrenceDetailPage({
  params,
  base,
}: {
  params: Promise<{ id: string }>;
  base: string;
}) {
  const [, { id }] = await Promise.all([requireAccess(), params]);
  if (!isUuid(id)) notFound();
  const item = await loadOrRedirect<OccurrenceDetail>(`pedagogical/occurrences/${id}/`);
  const types = item.can_edit ? await loadTypes() : [];
  const status = occurrenceStatus(item);
  const time = item.occurred_at_time ? ` às ${item.occurred_at_time.slice(0, 5)}` : "";
  return (
    <>
      <PageHeader
        title={item.student_name}
        description={`${item.type_name}, ${formatDate(item.occurred_on)}`}
        breadcrumbs={[{ label: "Ocorrências", href: base }, { label: item.student_name }]}
        actions={
          <>
            {item.can_edit ? (
              <OccurrenceDialog types={types} today={todayIso()} item={item} />
            ) : null}
            <OccurrenceActions item={item} />
          </>
        }
      />
      <div className="flex max-w-4xl flex-col gap-4">
        <Card>
          <CardHeader>
            <CardTitle>Registro</CardTitle>
            <CardDescription>Uso interno: a família não vê esta parte.</CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <Facts
              items={[
                {
                  label: "Situação",
                  value: <StatusBadge tone={status.tone}>{status.label}</StatusBadge>,
                },
                { label: "Quando", value: `${formatDate(item.occurred_on)}${time}` },
                { label: "Gravidade", value: severityLabel(item.severity) },
                { label: "RA", value: item.registration_number || "Não informado" },
                {
                  label: "Turma e unidade",
                  value: `${item.class_group_name || "Sem turma"}, ${item.unit_name}`,
                },
                {
                  label: "Registrada por",
                  value: `${item.recorded_by_name}, ${formatDateTime(item.created_at)}`,
                },
              ]}
            />
            <p className={TEXT}>{item.description}</p>
            {item.closed_reason ? (
              <div className="text-sm">
                <p className="text-text-muted">
                  {item.status === "cancelled"
                    ? `Motivo do cancelamento, por ${item.cancelled_by_name}`
                    : `Motivo do arquivamento, por ${item.decided_by_name}`}
                </p>
                <p className={TEXT}>{item.closed_reason}</p>
              </div>
            ) : null}
          </CardContent>
        </Card>
        {item.published_at ? (
          <Card>
            <CardHeader>
              <CardTitle>Comunicado à família</CardTitle>
              <CardDescription>É isto que o responsável lê no portal.</CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-4">
              <Facts
                items={[
                  { label: "Medida", value: measureText(item) },
                  {
                    label: "Comunicada por",
                    value: `${item.decided_by_name}, ${formatDateTime(item.published_at)}`,
                  },
                ]}
              />
              <p className={TEXT}>{item.family_message}</p>
            </CardContent>
          </Card>
        ) : null}
        {item.published_at && item.requires_acknowledgement ? (
          <Card>
            <CardHeader>
              <CardTitle>Ciência</CardTitle>
            </CardHeader>
            <CardContent>
              {item.acknowledgements.length === 0 ? (
                <p className="text-text-muted text-sm">Ninguém deu ciência ainda.</p>
              ) : (
                <ul className="divide-border divide-y text-sm">
                  {item.acknowledgements.map((a) => (
                    <li key={a.created_at} className="py-2 first:pt-0 last:pb-0">
                      <span className="font-medium">{a.person_name}</span>
                      <span className="text-text-muted block">
                        {a.channel === "portal" ? "Pelo portal" : "Presencial"},{" "}
                        {formatDateTime(a.created_at)}
                      </span>
                      {a.note ? <span className="block break-words">{a.note}</span> : null}
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>
        ) : null}
      </div>
    </>
  );
}
