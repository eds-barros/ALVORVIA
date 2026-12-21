import type { Metadata } from "next";

import { CalendarEvents } from "@/components/institution/calendar-events";
import { MonthCalendar } from "@/components/institution/month-calendar";
import { PageHeader } from "@/components/layout/page-header";
import { Field } from "@/components/ui/field";
import { FilterBar } from "@/components/ui/filter-bar";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import type { components } from "@/lib/api/schema";
import { todayIso } from "@/lib/format";
import { EVENT_KINDS } from "@/lib/institution";
import { isUuid, param, queryString, type SearchParams } from "@/lib/server/params";
import { getTenantAccess, loadOrRedirect, requirePermission } from "@/lib/server/session";

export const metadata: Metadata = { title: "Calendário acadêmico" };

type CalendarEvent = components["schemas"]["Event"];
type UnitOption = components["schemas"]["UnitOption"];

const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;

/** Intervalo padrão: o ano corrente inteiro. */
function defaultRange(): { from: string; to: string } {
  const year = new Date().getFullYear();
  return { from: `${year}-01-01`, to: `${year}-12-31` };
}

/** Feriados, recessos, dias letivos extras, eventos e prazos (HU-NUC-003). */
export default async function CalendarPage({
  searchParams,
}: {
  searchParams: Promise<SearchParams>;
}) {
  const [access, params] = await Promise.all([getTenantAccess(), searchParams]);
  requirePermission(access, "institution.calendar.view");
  const canManage = access.permissions.includes("institution.calendar.manage");
  const range = defaultRange();
  const unitParam = param(params, "unit_id", 36);
  const unit_id = isUuid(unitParam) ? unitParam : "";
  const kind = param(params, "kind", 20);
  const fromParam = param(params, "date_from", 10);
  const toParam = param(params, "date_to", 10);
  const date_from = ISO_DATE.test(fromParam) ? fromParam : range.from;
  const date_to = ISO_DATE.test(toParam) ? toParam : range.to;
  const [events, units] = await Promise.all([
    loadOrRedirect<CalendarEvent[]>(
      `institution/events/${queryString({ unit_id, kind, date_from, date_to })}`,
    ),
    loadOrRedirect<UnitOption[]>("institution/units/options/"),
  ]);

  return (
    <>
      <PageHeader
        title="Calendário acadêmico"
        description="Os eventos que suspendem aulas ou contam como dia letivo alteram o cômputo de dias letivos dos períodos."
      />
      <FilterBar clearHref="/app/calendario">
        <Field id="filter-unit" label="Unidade" optional className="sm:w-56">
          {(control) => (
            <Select {...control} name="unit_id" defaultValue={unit_id}>
              <option value="">Todas</option>
              {units.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.name}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field id="filter-kind" label="Tipo" optional className="sm:w-48">
          {(control) => (
            <Select {...control} name="kind" defaultValue={kind}>
              <option value="">Todos</option>
              {EVENT_KINDS.map((k) => (
                <option key={k.value} value={k.value}>
                  {k.label}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field id="filter-from" label="De" className="sm:w-44">
          {(control) => (
            <Input {...control} name="date_from" type="date" defaultValue={date_from} />
          )}
        </Field>
        <Field id="filter-to" label="Até" className="sm:w-44">
          {(control) => <Input {...control} name="date_to" type="date" defaultValue={date_to} />}
        </Field>
      </FilterBar>
      <div className="mb-6">
        <MonthCalendar
          key={`${date_from}:${date_to}:${unit_id}:${kind}`}
          events={events}
          today={todayIso()}
          from={date_from}
          to={date_to}
          unitId={unit_id}
          kind={kind}
        />
      </div>
      <CalendarEvents
        events={events}
        units={units}
        canManage={canManage}
        defaultUnitId={unit_id || (units[0]?.id ?? "")}
      />
    </>
  );
}
