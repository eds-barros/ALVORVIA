import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { MonthCalendar } from "@/components/institution/month-calendar";
import type { components } from "@/lib/api/schema";
import {
  addMonths,
  eventsOn,
  initialMonth,
  isWeekend,
  monthLabel,
  monthRange,
  monthsWithEvents,
  monthWeeks,
} from "@/lib/calendar";
import { todayIso } from "@/lib/format";
import { axeViolations, formatViolations } from "@/test/axe";
import { jsonResponse } from "@/test/jwt";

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

describe("helpers de mês", () => {
  it("lista meses com eventos e escolhe o mês inicial", () => {
    const items = [
      event("a", "holiday", "A", "2027-02-08", "2027-03-02"),
      event("b", "event", "B", "2027-07-01"),
    ];
    expect(monthRange({ year: 2027, month: 2 })).toEqual({ from: "2027-02-01", to: "2027-02-28" });
    expect(monthsWithEvents(items, "2027-01-01", "2027-12-31")).toEqual([
      { month: { year: 2027, month: 2 }, count: 1 },
      { month: { year: 2027, month: 3 }, count: 1 },
      { month: { year: 2027, month: 7 }, count: 1 },
    ]);
    expect(initialMonth("2026-12-21", "2027-01-01", "2027-12-31", items)).toEqual({
      year: 2027,
      month: 2,
    });
    const early = [event("c", "recess", "C", "2026-12-20", "2027-01-10")];
    expect(initialMonth("2026-12-21", "2027-01-01", "2027-12-31", early)).toEqual({
      year: 2027,
      month: 1,
    });
  });
});

describe("MonthCalendar", () => {
  const events = [
    event("1", "holiday", "Natal", "2026-12-25"),
    event("2", "recess", "Recesso", "2026-12-22", "2026-12-31"),
    event("3", "event", "A", "2026-12-11"),
    event("4", "deadline", "B", "2026-12-11"),
    event("5", "event", "C", "2026-12-11"),
    {
      ...event("6", "unknown", "D", "2026-12-11"),
      description: "Detalhe do evento",
      suspends_classes: true,
    },
    { ...event("7", "extra_school_day", "Reposição", "2026-12-12"), counts_as_school_day: true },
  ];

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("mostra o mês de hoje, os eventos por dia e os detalhes do dia", async () => {
    const user = userEvent.setup();
    const { container } = render(
      <MonthCalendar events={events} today="2026-12-21" from="2026-01-01" to="2026-12-31" />,
    );
    expect(screen.getByRole("heading", { name: /Dezembro de 2026/ })).toHaveTextContent(
      "7 evento(s)",
    );
    const christmas = screen.getByRole("cell", { name: /^25: / });
    expect(within(christmas).getByText("Natal")).toBeInTheDocument();
    expect(within(christmas).getByText("Recesso")).toBeInTheDocument();
    expect(screen.getByRole("cell", { name: "1: sem eventos" })).toBeInTheDocument();
    expect(container.querySelector('[aria-current="date"]')).toHaveTextContent("21");
    expect(screen.getByRole("navigation", { name: "Meses com eventos" })).toHaveTextContent(
      "Dezembro de 2026 · 7",
    );
    expect(formatViolations(await axeViolations(container))).toBe("");

    const busy = screen.getByRole("cell", { name: /^11: / });
    await user.click(within(busy).getByRole("button", { name: "+1 mais" }));
    const dialog = screen.getByRole("dialog");
    expect(dialog).toHaveTextContent("Eventos de 11/12/2026");
    expect(dialog).toHaveTextContent("4 evento(s) neste dia.");
    expect(dialog).toHaveTextContent("Detalhe do evento");
    expect(dialog).toHaveTextContent("Suspende aulas");
    await user.keyboard("{Escape}");
    await user.click(screen.getByRole("button", { name: "Reposição" }));
    expect(screen.getByRole("dialog")).toHaveTextContent("Conta como letivo");
  });

  it("navega livremente e busca na API os meses fora do intervalo", async () => {
    const outside = event("9", "holiday", "Carnaval", "2027-02-08", "2027-02-09");
    const fetchMock = vi.fn(async (url: string) =>
      url.includes("date_from=2027-02-01") ? jsonResponse([outside]) : jsonResponse([]),
    );
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    render(
      <MonthCalendar
        events={events}
        today="2026-12-21"
        from="2026-12-01"
        to="2026-12-31"
        unitId="u1"
        kind="holiday"
      />,
    );
    await user.click(screen.getByRole("button", { name: "Próximo mês" }));
    expect(screen.getByRole("heading", { name: /Janeiro de 2027/ })).toBeInTheDocument();
    expect(await screen.findByText("0 evento(s)")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Próximo mês" }));
    expect(await screen.findAllByRole("button", { name: "Carnaval" })).toHaveLength(2);
    expect(fetchMock.mock.calls.at(-1)?.[0]).toBe(
      "/api/bff/institution/events?unit_id=u1&kind=holiday&date_from=2027-02-01&date_to=2027-02-28",
    );
    const calls = fetchMock.mock.calls.length;
    await user.click(screen.getByRole("button", { name: "Mês anterior" }));
    await user.click(screen.getByRole("button", { name: "Próximo mês" }));
    expect(fetchMock.mock.calls.length).toBe(calls); // mês já carregado
    await user.click(screen.getByRole("button", { name: "Hoje" }));
    expect(screen.getByRole("heading", { name: /Dezembro de 2026/ })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Mês anterior" }));
    expect(screen.getByRole("heading", { name: /Novembro de 2026/ })).toBeInTheDocument();
  });

  it("mistura as provas aos eventos e as busca nos meses fora do intervalo", async () => {
    const exam = {
      id: "x1",
      section_id: "s1",
      class_group_id: "c1",
      unit_id: "u1",
      unit_name: "Centro",
      class_group_name: "1º A",
      subject_name: "Matemática",
      name: "Prova bimestral",
      date: "2027-01-20",
      start_time: "08:00",
      content: "Frações",
      is_published: false,
    };
    const fetchMock = vi.fn(async (url: string) =>
      jsonResponse(url.includes("academic/exams") ? [exam] : []),
    );
    vi.stubGlobal("fetch", fetchMock);
    const user = userEvent.setup();
    const props = { events: [], today: "2026-12-21", from: "2026-12-01", to: "2026-12-31" };
    const { unmount } = render(<MonthCalendar {...props} withExams classGroupId="c1" />);
    expect(screen.getByRole("list", { name: "Legenda" })).toHaveTextContent("Prova");
    await user.click(screen.getByRole("button", { name: "Próximo mês" }));
    await user.click(await screen.findByRole("button", { name: "1º A: Matemática" }));
    const dialog = screen.getByRole("dialog");
    expect(dialog).toHaveTextContent("Prova bimestral, às 08:00");
    expect(dialog).toHaveTextContent("Matéria: Frações");
    expect(dialog).toHaveTextContent("Rascunho");
    expect(fetchMock.mock.calls.map((c) => c[0])).toEqual([
      "/api/bff/institution/events?date_from=2027-01-01&date_to=2027-01-31",
      "/api/bff/academic/exams?class_group_id=c1&date_from=2027-01-01&date_to=2027-01-31",
    ]);
    unmount();

    fetchMock.mockClear();
    render(<MonthCalendar {...props} withExams kind="exam" />);
    await user.click(screen.getByRole("button", { name: "Próximo mês" }));
    await screen.findByRole("button", { name: "1º A: Matemática" });
    expect(fetchMock).toHaveBeenCalledOnce();
  });

  it("avisa quando não consegue carregar o mês e usa os atalhos", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => jsonResponse({ code: "error", detail: "Falhou" }, 500)),
    );
    const user = userEvent.setup();
    const items = [event("1", "event", "Feira", "2027-09-18")];
    render(<MonthCalendar events={items} today="2026-12-21" from="2027-01-01" to="2027-12-31" />);
    expect(screen.getByRole("heading", { name: /Setembro de 2027/ })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Hoje" }));
    expect(
      await screen.findByText("Não foi possível carregar os eventos deste mês"),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Setembro de 2027 · 1" }));
    expect(screen.getByRole("button", { name: "Feira" })).toBeInTheDocument();
  });
});
