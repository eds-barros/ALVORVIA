import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { MonthCalendar } from "@/components/institution/month-calendar";
import type { components } from "@/lib/api/schema";
import {
  addMonths,
  eventsOn,
  initialMonth,
  isWeekend,
  monthLabel,
  monthWeeks,
} from "@/lib/calendar";
import { todayIso } from "@/lib/format";
import { axeViolations, formatViolations } from "@/test/axe";

type CalendarEvent = components["schemas"]["Event"];

function event(id: string, kind: string, title: string, start: string, end = start): CalendarEvent {
  return {
    id,
    unit_id: "u1",
    academic_period_id: null,
    kind: kind as CalendarEvent["kind"],
    title,
    description: "",
    start_date: start,
    end_date: end,
    suspends_classes: false,
    counts_as_school_day: false,
    is_public: true,
  };
}

describe("lib/calendar", () => {
  it("monta as semanas de domingo a sábado", () => {
    const weeks = monthWeeks({ year: 2026, month: 12 });
    expect(weeks).toHaveLength(5);
    expect(weeks[0]?.[0]).toBe("2026-11-29");
    expect(weeks[4]?.[6]).toBe("2027-01-02");
    expect(monthWeeks({ year: 2026, month: 2 })).toHaveLength(4); // fevereiro de 2026 começa no domingo
  });

  it("navega entre meses e rotula", () => {
    expect(addMonths({ year: 2026, month: 12 }, 1)).toEqual({ year: 2027, month: 1 });
    expect(addMonths({ year: 2026, month: 1 }, -1)).toEqual({ year: 2025, month: 12 });
    expect(monthLabel({ year: 2026, month: 3 })).toBe("Março de 2026");
    expect(isWeekend("2026-12-20")).toBe(true);
    expect(isWeekend("2026-12-21")).toBe(false);
    expect(initialMonth("2026-12-21", "2026-01-01", "2026-12-31")).toEqual({
      year: 2026,
      month: 12,
    });
    expect(initialMonth("2027-05-01", "2026-03-01", "2026-12-31")).toEqual({
      year: 2026,
      month: 3,
    });
  });

  it("encontra eventos de vários dias e a data de hoje no fuso da instituição", () => {
    const recess = event("r", "recess", "Recesso", "2026-12-22", "2026-12-31");
    expect(eventsOn([recess], "2026-12-22")).toEqual([recess]);
    expect(eventsOn([recess], "2026-12-31")).toEqual([recess]);
    expect(eventsOn([recess], "2027-01-01")).toEqual([]);
    expect(todayIso(new Date("2026-12-22T01:00:00Z"))).toBe("2026-12-21"); // 22h em São Paulo
  });
});

describe("MonthCalendar", () => {
  const events = [
    event("1", "holiday", "Natal", "2026-12-25"),
    event("2", "recess", "Recesso", "2026-12-22", "2026-12-31"),
    event("3", "event", "A", "2026-12-11"),
    event("4", "deadline", "B", "2026-12-11"),
    event("5", "event", "C", "2026-12-11"),
    event("6", "unknown", "D", "2026-12-11"),
  ];

  it("mostra o mês de hoje, os eventos por dia e o excedente", async () => {
    const { container } = render(
      <MonthCalendar events={events} today="2026-12-21" from="2026-01-01" to="2026-12-31" />,
    );
    expect(screen.getByRole("heading", { name: "Dezembro de 2026" })).toBeInTheDocument();
    const christmas = screen.getByRole("cell", { name: /^25: / });
    expect(within(christmas).getByText("Natal")).toBeInTheDocument();
    expect(within(christmas).getByText("Recesso")).toBeInTheDocument();
    const busy = screen.getByRole("cell", { name: /^11: / });
    expect(within(busy).getByText("+1 mais")).toHaveAttribute("title", "unknown: D");
    expect(screen.getByRole("cell", { name: "1: sem eventos" })).toBeInTheDocument();
    expect(container.querySelector('[aria-current="date"]')).toHaveTextContent("21");
    expect(screen.getByRole("button", { name: "Próximo mês" })).toBeDisabled();
    expect(formatViolations(await axeViolations(container))).toBe("");
  });

  it("navega dentro do intervalo e volta para hoje", async () => {
    const user = userEvent.setup();
    render(<MonthCalendar events={events} today="2026-12-21" from="2026-11-01" to="2026-12-31" />);
    await user.click(screen.getByRole("button", { name: "Mês anterior" }));
    expect(screen.getByRole("heading", { name: "Novembro de 2026" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Mês anterior" })).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "Hoje" }));
    expect(screen.getByRole("heading", { name: "Dezembro de 2026" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Mês anterior" }));
    await user.click(screen.getByRole("button", { name: "Próximo mês" }));
    expect(screen.getByRole("heading", { name: "Dezembro de 2026" })).toBeInTheDocument();
  });

  it("desabilita Hoje fora do intervalo", () => {
    render(<MonthCalendar events={[]} today="2026-12-21" from="2025-01-01" to="2025-12-31" />);
    expect(screen.getByRole("heading", { name: "Janeiro de 2025" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Hoje" })).toBeDisabled();
  });
});
