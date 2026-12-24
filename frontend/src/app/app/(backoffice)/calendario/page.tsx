import type { Metadata } from "next";

import { ExamSchedule } from "@/components/academic/exam-schedule";
import { CalendarEvents } from "@/components/institution/calendar-events";
import { MonthCalendar } from "@/components/institution/month-calendar";
import { PageHeader } from "@/components/layout/page-header";
import { Field } from "@/components/ui/field";
import { FilterBar } from "@/components/ui/filter-bar";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import type { components } from "@/lib/api/schema";
import { todayIso } from "@/lib/format";
import { examClasses, examToCalendar, type Exam, type ExamClassOption } from "@/lib/exams";
import { CALENDAR_KINDS, EVENT_KINDS, EXAM_KIND } from "@/lib/institution";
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

const EXAM_MANAGE = "academic.exam.manage";
const EXAM_READERS = [EXAM_MANAGE, "academic.diary.view", "academic.diary.edit"];

/** Feriados, recessos, dias letivos extras, eventos, prazos e provas (HU-NUC-003, HU-ACA-007). */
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
  const classParam = param(params, "class_group_id", 36);
  const class_group_id = isUuid(classParam) ? classParam : "";
  const seesExams =
    access.modules.includes("academic") &&
    EXAM_READERS.some((code) => access.permissions.includes(code));
  const managesExams = seesExams && access.permissions.includes(EXAM_MANAGE);
  const showExams = seesExams && (kind === "" || kind === EXAM_KIND);
  const showEvents = kind !== EXAM_KIND;
  const [events, units, allExams, examOptions] = await Promise.all([
    showEvents
      ? loadOrRedirect<CalendarEvent[]>(
          `institution/events/${queryString({ unit_id, kind, date_from, date_to })}`,
        )
      : [],
    loadOrRedirect<UnitOption[]>("institution/units/options/"),
    showExams
      ? loadOrRedirect<Exam[]>(`academic/exams/${queryString({ unit_id, date_from, date_to })}`)
      : [],
    managesExams ? loadOrRedirect<ExamClassOption[]>("academic/exams/options/") : [],
  ]);
  const classes = examClasses(allExams);
  const exams = class_group_id
    ? allExams.filter((e) => e.class_group_id === class_group_id)
    : allExams;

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
              {(seesExams ? CALENDAR_KINDS : EVENT_KINDS).map((k) => (
                <option key={k.value} value={k.value}>
                  {k.label}
                </option>
              ))}
            </Select>
          )}
        </Field>
        {showExams && (classes.length > 0 || class_group_id) ? (
          <Field id="filter-class" label="Turma das provas" optional className="sm:w-48">
            {(control) => (
              <Select {...control} name="class_group_id" defaultValue={class_group_id}>
                <option value="">Todas</option>
                {classes.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name}
                  </option>
                ))}
              </Select>
            )}
          </Field>
        ) : null}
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
          key={`${date_from}:${date_to}:${unit_id}:${kind}:${class_group_id}`}
          events={[...events, ...exams.map(examToCalendar)]}
          today={todayIso()}
          from={date_from}
          to={date_to}
          unitId={unit_id}
          kind={kind}
          withExams={showExams}
          classGroupId={class_group_id}
        />
      </div>
      {showExams ? (
        <section aria-labelledby="provas" className="mb-8">
          <h2 id="provas" className="mb-3 text-lg font-bold">
            Provas
          </h2>
          <ExamSchedule
            exams={exams}
            options={examOptions}
            canManage={managesExams}
            defaultClassId={class_group_id}
            from={date_from}
            to={date_to}
          />
        </section>
      ) : null}
      {showEvents ? (
        <section aria-labelledby="eventos">
          <h2 id="eventos" className="mb-3 text-lg font-bold">
            Eventos
          </h2>
          <CalendarEvents
            events={events}
            units={units}
            canManage={canManage}
            defaultUnitId={unit_id || (units[0]?.id ?? "")}
          />
        </section>
      ) : null}
    </>
  );
}
