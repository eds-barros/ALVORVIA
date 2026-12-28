import { Clock, Search } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { PageHeader } from "@/components/layout/page-header";
import { TimetableClasses } from "@/components/scheduling/timetable-classes";
import { Button } from "@/components/ui/button";
import { CountUp } from "@/components/ui/count-up";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterBar } from "@/components/ui/filter-bar";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { isUuid, param, type SearchParams } from "@/lib/server/params";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";
import { TIMETABLES, type TimetableClass } from "@/lib/timetable";

export const metadata: Metadata = { title: "Quadro de horários" };

const SITUATIONS: Record<string, { label: string; match: (r: TimetableClass) => boolean }> = {
  publicado: { label: "Com quadro publicado", match: (r) => !!(r.current_from ?? r.next_from) },
  sem_quadro: { label: "Sem quadro publicado", match: (r) => !(r.current_from ?? r.next_from) },
  rascunho: { label: "Rascunho aberto", match: (r) => r.has_draft },
  conflito: { label: "Com conflito", match: (r) => r.conflicts > 0 },
};

/** Turmas e a situação do quadro de horários de cada uma (C10.4). */
export default async function TimetablesPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requireModule(access, "academic");
  requirePermission(access, "scheduling.timetable.view");
  const all = await loadOrRedirect<TimetableClass[]>("scheduling/classes/");
  const unit = param(params, "unit_id", 40);
  const situation = param(params, "situacao", 20);
  const filters = {
    q: param(params, "q", 60),
    unit_id: isUuid(unit) ? unit : "",
    situation: situation in SITUATIONS ? situation : "",
  };
  const units = new Map(all.map((r) => [r.unit_id, r.unit_name]));
  const inUnit = all.filter((r) => !filters.unit_id || r.unit_id === filters.unit_id);
  const rows = inUnit.filter(
    (r) =>
      r.name.toLocaleLowerCase("pt-BR").includes(filters.q.toLocaleLowerCase("pt-BR")) &&
      (!filters.situation || SITUATIONS[filters.situation]!.match(r)),
  );

  return (
    <>
      <PageHeader
        title="Quadro de horários"
        description="As aulas da semana de cada turma, com aviso de professor ou sala em dois lugares."
        actions={
          <>
            <Button asChild variant="secondary">
              <Link href={`${TIMETABLES}/consulta`}>
                <Search aria-hidden="true" />
                Por professor ou sala
              </Link>
            </Button>
            <Button asChild variant="secondary">
              <Link href={`${TIMETABLES}/configuracao`}>
                <Clock aria-hidden="true" />
                Horários de aula
              </Link>
            </Button>
          </>
        }
      />
      {all.length === 0 ? (
        <EmptyState
          icon={Clock}
          title="Nenhuma turma em período aberto"
          description="O quadro é montado por turma. Cadastre as turmas do período letivo em Turmas."
        />
      ) : (
        <>
          <dl className="mb-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
            {Object.entries(SITUATIONS).map(([key, s]) => (
              <div key={key} className="border-border bg-surface rounded-md border px-4 py-3">
                <dt className="text-text-muted text-sm">{s.label}</dt>
                <dd className="text-xl font-semibold tabular-nums">
                  <CountUp value={inUnit.filter(s.match).length} />
                </dd>
              </div>
            ))}
          </dl>
          <FilterBar clearHref={TIMETABLES}>
            <label className="flex flex-col gap-1 text-sm sm:w-56">
              <span className="font-medium">Turma</span>
              <Input name="q" defaultValue={filters.q} />
            </label>
            {units.size > 1 ? (
              <label className="flex flex-col gap-1 text-sm sm:w-52">
                <span className="font-medium">Unidade</span>
                <Select name="unit_id" defaultValue={filters.unit_id}>
                  <option value="">Todas</option>
                  {[...units].map(([id, name]) => (
                    <option key={id} value={id}>
                      {name}
                    </option>
                  ))}
                </Select>
              </label>
            ) : null}
            <label className="flex flex-col gap-1 text-sm sm:w-56">
              <span className="font-medium">Situação</span>
              <Select name="situacao" defaultValue={filters.situation}>
                <option value="">Todas</option>
                {Object.entries(SITUATIONS).map(([key, s]) => (
                  <option key={key} value={key}>
                    {s.label}
                  </option>
                ))}
              </Select>
            </label>
          </FilterBar>
          {rows.length === 0 ? (
            <EmptyState
              icon={Clock}
              title="Nenhuma turma com esses filtros"
              description="Revise a busca ou limpe os filtros."
            />
          ) : (
            <TimetableClasses rows={rows} />
          )}
        </>
      )}
    </>
  );
}
