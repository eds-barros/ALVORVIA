"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { InlineAlert } from "@/components/ui/inline-alert";
import { ScrollRegion } from "@/components/ui/scroll-region";
import { StatusBadge } from "@/components/ui/status-badge";
import {
  addMonths,
  eventsInMonth,
  eventsOn,
  initialMonth,
  isWeekend,
  type Month,
  monthKey,
  monthLabel,
  monthOf,
  monthRange,
  monthsWithEvents,
  monthWeeks,
  WEEK_HEADER,
} from "@/lib/calendar";
import { bff } from "@/lib/client/bff";
import { formatDate } from "@/lib/format";
import { examToCalendar, type CalendarItem, type Exam } from "@/lib/exams";
import { CALENDAR_KINDS, EVENT_KINDS, EXAM_KIND, eventKindLabel } from "@/lib/institution";
import { queryString } from "@/lib/server/params";
import { cn } from "@/lib/utils";

/** Cor por tipo de evento; tokens com versão clara e escura. */
export const KIND_STYLES: Record<string, string> = {
  holiday: "bg-danger-surface text-danger border-danger/40",
  recess: "bg-warning-surface text-warning border-warning/40",
  non_school_day: "bg-surface-muted text-text-muted border-border",
  extra_school_day: "bg-success-surface text-success border-success/40",
  event: "bg-info-surface text-info border-info/40",
  deadline: "bg-surface text-link border-link/50",
  // Preenchida com a cor da escola: é o que a família mais procura no mês.
  exam: "bg-brand text-brand-foreground border-brand",
};

const MAX_PER_DAY = 3;

export interface MonthCalendarProps {
  /** Eventos do intervalo filtrado (os mesmos da lista). */
  events: readonly CalendarItem[];
  /** Hoje (AAAA-MM-DD), calculado no servidor para não divergir na hidratação. */
  today: string;
  /** Intervalo do filtro. Fora dele, a grade busca os eventos do mês na API. */
  from: string;
  to: string;
  /** Filtros de unidade e tipo, repetidos na busca dos meses fora do intervalo. */
  unitId?: string;
  kind?: string;
  /** Mostra as provas (módulo acadêmico), com a turma do filtro. */
  withExams?: boolean;
  classGroupId?: string;
}

/** Eventos e provas de um mês fora do intervalo já carregado. `null` = falhou. */
async function fetchMonth(
  range: { from: string; to: string },
  filters: { unitId: string; kind: string; withExams: boolean; classGroupId: string },
): Promise<CalendarItem[] | null> {
  const { unitId: unit_id, kind, withExams, classGroupId: class_group_id } = filters;
  const dates = { date_from: range.from, date_to: range.to };
  const [events, exams] = await Promise.all([
    kind === EXAM_KIND
      ? null
      : bff<CalendarItem[]>("GET", `institution/events${queryString({ unit_id, kind, ...dates })}`),
    withExams && (kind === "" || kind === EXAM_KIND)
      ? bff<Exam[]>("GET", `academic/exams${queryString({ unit_id, class_group_id, ...dates })}`)
      : null,
  ]);
  if ((events && !events.ok) || (exams && !exams.ok)) return null;
  return [...(events?.data ?? []), ...(exams?.data ?? []).map(examToCalendar)];
}

function dateSpan(event: CalendarItem): string {
  return event.start_date === event.end_date
    ? formatDate(event.start_date)
    : `${formatDate(event.start_date)} a ${formatDate(event.end_date)}`;
}

/** Grade mensal com os eventos do calendário acadêmico (visão complementar à lista). */
export function MonthCalendar({
  events,
  today,
  from,
  to,
  unitId = "",
  kind = "",
  withExams = false,
  classGroupId = "",
}: MonthCalendarProps) {
  const [month, setMonth] = useState<Month>(() => initialMonth(today, from, to, events));
  const [fetched, setFetched] = useState<Record<number, CalendarItem[]>>({});
  const [failed, setFailed] = useState(false);
  const [openDay, setOpenDay] = useState<string | null>(null);
  const key = monthKey(month);
  const range = monthRange(month);
  const inRange = range.from >= from && range.to <= to;

  useEffect(() => {
    if (inRange || fetched[key]) return;
    let active = true;
    void fetchMonth(
      { from: range.from, to: range.to },
      { unitId, kind, withExams, classGroupId },
    ).then((items) => {
      if (!active) return;
      setFailed(items === null);
      if (items) setFetched((current) => ({ ...current, [key]: items }));
    });
    return () => {
      active = false;
    };
  }, [inRange, fetched, key, range.from, range.to, unitId, kind, withExams, classGroupId]);

  const loading = !inRange && !fetched[key] && !failed;
  const visible = inRange ? eventsInMonth(events, month) : (fetched[key] ?? []);
  const label = monthLabel(month);
  const shortcuts = monthsWithEvents(events, from, to);
  const dayEvents = openDay ? eventsOn(visible, openDay) : [];

  return (
    <section aria-label="Calendário visual" className="border-border bg-surface rounded-lg border">
      <div className="border-border flex flex-wrap items-center justify-between gap-2 border-b p-3">
        <h2 className="text-base font-semibold" aria-live="polite">
          {label}
          <span className="text-text-muted ml-2 text-sm font-normal">
            {loading ? "carregando…" : `${visible.length} evento(s)`}
          </span>
        </h2>
        <span className="inline-flex gap-1">
          <Button
            variant="ghost"
            size="sm"
            aria-label="Mês anterior"
            onClick={() => setMonth(addMonths(month, -1))}
          >
            <ChevronLeft aria-hidden="true" />
          </Button>
          <Button variant="secondary" size="sm" onClick={() => setMonth(monthOf(today))}>
            Hoje
          </Button>
          <Button
            variant="ghost"
            size="sm"
            aria-label="Próximo mês"
            onClick={() => setMonth(addMonths(month, 1))}
          >
            <ChevronRight aria-hidden="true" />
          </Button>
        </span>
      </div>
      {shortcuts.length ? (
        <nav aria-label="Meses com eventos" className="border-border border-b px-3 py-2">
          <ul className="flex flex-wrap gap-1.5 text-xs">
            {shortcuts.map((s) => {
              const current = monthKey(s.month) === key;
              return (
                <li key={monthKey(s.month)}>
                  <button
                    type="button"
                    aria-current={current ? "true" : undefined}
                    onClick={() => setMonth(s.month)}
                    className={cn(
                      "rounded-full border px-2.5 py-1",
                      current
                        ? "border-brand bg-brand text-brand-foreground"
                        : "border-border text-text hover:bg-surface-muted",
                    )}
                  >
                    {monthLabel(s.month)} · {s.count}
                  </button>
                </li>
              );
            })}
          </ul>
        </nav>
      ) : null}
      {failed ? (
        <InlineAlert
          tone="danger"
          title="Não foi possível carregar os eventos deste mês"
          className="m-3"
        />
      ) : null}
      <ScrollRegion label={`Eventos de ${label}`} className="overflow-x-auto">
        <table className="w-full min-w-[42rem] table-fixed border-collapse text-sm">
          <caption className="sr-only">Eventos de {label}</caption>
          <thead>
            <tr>
              {WEEK_HEADER.map((d) => (
                <th
                  key={d.short}
                  scope="col"
                  abbr={d.label}
                  className="text-text-muted border-border border-b px-2 py-1.5 text-left text-xs font-medium"
                >
                  {d.short}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {monthWeeks(month).map((week) => (
              <tr key={week[0]}>
                {week.map((day) => {
                  const inMonth = monthKey(monthOf(day)) === key;
                  const onDay = inMonth ? eventsOn(visible, day) : [];
                  const extra = onDay.length - MAX_PER_DAY;
                  const isToday = day === today;
                  const dayNumber = Number(day.slice(8));
                  return (
                    <td
                      key={day}
                      aria-label={
                        inMonth
                          ? `${dayNumber}: ${
                              onDay.length
                                ? onDay
                                    .map((e) => `${eventKindLabel(e.kind)}, ${e.title}`)
                                    .join("; ")
                                : "sem eventos"
                            }`
                          : undefined
                      }
                      className={cn(
                        "border-border h-24 border-t border-r align-top last:border-r-0",
                        !inMonth && "bg-surface-stripe",
                        inMonth && isWeekend(day) && "bg-surface-muted/50",
                      )}
                    >
                      {inMonth ? (
                        <div className="flex h-full flex-col gap-1 p-1.5">
                          <span
                            aria-current={isToday ? "date" : undefined}
                            className={cn(
                              "inline-flex size-6 items-center justify-center rounded-full text-xs",
                              isToday
                                ? "bg-brand text-brand-foreground font-semibold"
                                : "text-text-muted",
                            )}
                          >
                            {dayNumber}
                          </span>
                          {onDay.slice(0, MAX_PER_DAY).map((e) => (
                            <button
                              key={e.id}
                              type="button"
                              title={`${eventKindLabel(e.kind)}: ${e.title}`}
                              onClick={() => setOpenDay(day)}
                              className={cn(
                                "min-h-6 truncate rounded border px-1.5 py-0.5 text-left text-xs leading-tight hover:brightness-95",
                                KIND_STYLES[e.kind] ?? KIND_STYLES.event,
                              )}
                            >
                              {e.title}
                            </button>
                          ))}
                          {extra > 0 ? (
                            <button
                              type="button"
                              onClick={() => setOpenDay(day)}
                              className="text-link min-h-6 text-left text-xs underline-offset-2 hover:underline"
                            >
                              +{extra} mais
                            </button>
                          ) : null}
                        </div>
                      ) : null}
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </ScrollRegion>
      <ul aria-label="Legenda" className="border-border flex flex-wrap gap-2 border-t p-3 text-xs">
        {(withExams ? CALENDAR_KINDS : EVENT_KINDS).map((k) => (
          <li key={k.value} className={cn("rounded border px-2 py-0.5", KIND_STYLES[k.value])}>
            {k.label}
          </li>
        ))}
      </ul>
      <Dialog open={openDay !== null} onOpenChange={(open) => !open && setOpenDay(null)}>
        <DialogContent>
          <DialogTitle>Eventos de {openDay ? formatDate(openDay) : ""}</DialogTitle>
          <DialogDescription>{dayEvents.length} evento(s) neste dia.</DialogDescription>
          <ul className="flex flex-col gap-3">
            {dayEvents.map((e) => (
              <li
                key={e.id}
                className={cn("rounded-md border p-3", KIND_STYLES[e.kind] ?? KIND_STYLES.event)}
              >
                <p className="font-medium">{e.title}</p>
                <p className="text-xs">
                  {eventKindLabel(e.kind)} · {dateSpan(e)}
                </p>
                {e.suspends_classes || e.counts_as_school_day ? (
                  <p className="mt-2">
                    <StatusBadge tone={e.suspends_classes ? "warning" : "success"}>
                      {e.suspends_classes ? "Suspende aulas" : "Conta como letivo"}
                    </StatusBadge>
                  </p>
                ) : null}
                {e.description ? (
                  <p
                    className={cn(
                      "mt-2 text-sm whitespace-pre-line",
                      e.kind !== EXAM_KIND && "text-text",
                    )}
                  >
                    {e.description}
                  </p>
                ) : null}
              </li>
            ))}
          </ul>
        </DialogContent>
      </Dialog>
    </section>
  );
}
