"use client";

import { ChevronLeft, ChevronRight } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import type { components } from "@/lib/api/schema";
import {
  addMonths,
  eventsOn,
  initialMonth,
  isWeekend,
  monthKey,
  monthLabel,
  monthOf,
  monthWeeks,
  WEEK_HEADER,
} from "@/lib/calendar";
import { cn } from "@/lib/utils";
import { EVENT_KINDS, eventKindLabel } from "@/lib/institution";

type CalendarEvent = components["schemas"]["Event"];

/** Cor por tipo de evento; tokens com versão clara e escura. */
export const KIND_STYLES: Record<string, string> = {
  holiday: "bg-danger-surface text-danger border-danger/40",
  recess: "bg-warning-surface text-warning border-warning/40",
  non_school_day: "bg-surface-muted text-text-muted border-border",
  extra_school_day: "bg-success-surface text-success border-success/40",
  event: "bg-info-surface text-info border-info/40",
  deadline: "bg-surface text-link border-link/50",
};

const MAX_PER_DAY = 3;

export interface MonthCalendarProps {
  events: readonly CalendarEvent[];
  /** Hoje (AAAA-MM-DD), calculado no servidor para não divergir na hidratação. */
  today: string;
  /** Intervalo do filtro: a navegação fica dentro dele. */
  from: string;
  to: string;
}

/** Grade mensal com os eventos do intervalo filtrado (visão complementar à lista). */
export function MonthCalendar({ events, today, from, to }: MonthCalendarProps) {
  const [month, setMonth] = useState(() => initialMonth(today, from, to));
  const first = monthKey(monthOf(from));
  const last = monthKey(monthOf(to));
  const current = monthKey(month);
  const label = monthLabel(month);

  return (
    <section aria-label="Calendário visual" className="border-border bg-surface rounded-lg border">
      <div className="border-border flex flex-wrap items-center justify-between gap-2 border-b p-3">
        <h2 className="text-base font-semibold" aria-live="polite">
          {label}
        </h2>
        <span className="inline-flex gap-1">
          <Button
            variant="ghost"
            size="sm"
            aria-label="Mês anterior"
            disabled={current <= first}
            onClick={() => setMonth(addMonths(month, -1))}
          >
            <ChevronLeft aria-hidden="true" />
          </Button>
          <Button
            variant="secondary"
            size="sm"
            disabled={!(from <= today && today <= to)}
            onClick={() => setMonth(monthOf(today))}
          >
            Hoje
          </Button>
          <Button
            variant="ghost"
            size="sm"
            aria-label="Próximo mês"
            disabled={current >= last}
            onClick={() => setMonth(addMonths(month, 1))}
          >
            <ChevronRight aria-hidden="true" />
          </Button>
        </span>
      </div>
      <div className="overflow-x-auto">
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
                  const inMonth = monthKey(monthOf(day)) === current;
                  const dayEvents = inMonth ? eventsOn(events, day) : [];
                  const extra = dayEvents.length - MAX_PER_DAY;
                  const isToday = day === today;
                  return (
                    <td
                      key={day}
                      aria-label={
                        inMonth
                          ? `${Number(day.slice(8))}: ${
                              dayEvents.length
                                ? dayEvents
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
                            {Number(day.slice(8))}
                          </span>
                          {dayEvents.slice(0, MAX_PER_DAY).map((e) => (
                            <span
                              key={e.id}
                              title={`${eventKindLabel(e.kind)}: ${e.title}`}
                              className={cn(
                                "truncate rounded border px-1.5 py-0.5 text-xs leading-tight",
                                KIND_STYLES[e.kind] ?? KIND_STYLES.event,
                              )}
                            >
                              {e.title}
                            </span>
                          ))}
                          {extra > 0 ? (
                            <span
                              className="text-text-muted text-xs"
                              title={dayEvents
                                .slice(MAX_PER_DAY)
                                .map((e) => `${eventKindLabel(e.kind)}: ${e.title}`)
                                .join("; ")}
                            >
                              +{extra} mais
                            </span>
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
      </div>
      <ul aria-label="Legenda" className="border-border flex flex-wrap gap-2 border-t p-3 text-xs">
        {EVENT_KINDS.map((k) => (
          <li key={k.value} className={cn("rounded border px-2 py-0.5", KIND_STYLES[k.value])}>
            {k.label}
          </li>
        ))}
      </ul>
    </section>
  );
}
