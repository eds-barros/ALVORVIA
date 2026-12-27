import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { HomeDashboard } from "@/components/dashboard/home-dashboard";
import {
  addDays,
  buildDashboard,
  daysBetween,
  type DashboardAnnouncement,
  type DashboardPeriod,
  greeting,
  relativeDay,
} from "@/lib/dashboard";

const TODAY = "2026-12-21";
const SCHOOL = {
  active_students: 50,
  active_class_groups: 2,
  contracts_failed: 0,
  failed_enrollment_id: null,
};

const period = (over: Partial<DashboardPeriod>): DashboardPeriod => ({
  id: "p",
  name: "2026",
  unit_name: "Campus Norte",
  status: "in_progress",
  start_date: "2026-02-01",
  end_date: "2026-12-31",
  ...over,
});

const announcement = (over: Partial<DashboardAnnouncement>): DashboardAnnouncement => ({
  id: "a",
  title: "Reunião",
  status: "published",
  requires_ack: true,
  recipients_total: 10,
  ack_total: 2,
  expires_on: null,
  ...over,
});

describe("datas", () => {
  it("soma e subtrai dias e descreve a distância", () => {
    expect(addDays("2026-12-31", 1)).toBe("2027-01-01");
    expect(daysBetween("2026-12-21", "2026-12-31")).toBe(10);
    expect(relativeDay(TODAY, "2026-12-20")).toBe("Em andamento");
    expect(relativeDay(TODAY, TODAY)).toBe("Hoje");
    expect(relativeDay(TODAY, "2026-12-22")).toBe("Amanhã");
    expect(relativeDay(TODAY, "2026-12-26")).toBe("Em 5 dias");
  });

  it("cumprimenta conforme a hora", () => {
    expect(greeting(8)).toBe("Bom dia");
    expect(greeting(13)).toBe("Boa tarde");
    expect(greeting(20)).toBe("Boa noite");
  });
});

describe("buildDashboard", () => {
  it("sem fontes não gera indicadores nem pendências", () => {
    expect(buildDashboard({ today: TODAY })).toEqual({ actions: [], kpis: [], upcoming: [] });
  });

  it("aponta períodos a iniciar, vencidos e terminando, por urgência", () => {
    const { actions, kpis } = buildDashboard({
      today: TODAY,
      periods: [
        period({ id: "ending" }),
        period({ id: "late", status: "planned", start_date: "2026-12-01" }),
        period({ id: "over", end_date: "2026-12-10" }),
        period({ id: "far", end_date: "2027-06-30" }),
        period({ id: "future", status: "planned", start_date: "2027-02-01" }),
      ],
    });
    expect(actions.map((a) => a.key)).toEqual([
      "period-close-over",
      "period-start-late",
      "period-ending-ending",
    ]);
    expect(actions[2]?.title).toContain("10 dias");
    expect(kpis[0]).toMatchObject({ value: 3, hint: "2 planejados" });
  });

  it("aponta rascunhos e confirmações baixas de comunicados ativos", () => {
    const { actions, kpis } = buildDashboard({
      today: TODAY,
      announcements: [
        announcement({ id: "low" }),
        announcement({ id: "ok", ack_total: 9 }),
        announcement({ id: "expired", expires_on: "2026-12-01" }),
        announcement({ id: "noack", requires_ack: false }),
        announcement({ id: "empty", recipients_total: 0 }),
        announcement({ id: "d1", status: "draft", title: "Festa" }),
      ],
    });
    expect(actions.map((a) => a.key)).toEqual(["announcement-ack-low", "announcement-drafts"]);
    expect(actions[0]?.detail).toContain("2 de 10");
    expect(actions[1]?.detail).toBe("Festa");
    expect(kpis[0]).toMatchObject({ value: 5, hint: "1 rascunho" });
  });

  it("aponta a caixa de entrada e importações pendentes ou com falha", () => {
    const { actions, kpis } = buildDashboard({
      today: TODAY,
      inbox: { unread: 3, pending_ack: 1 },
      imports: [
        { id: "v", file_name: "a.csv", status: "validated" },
        { id: "f", file_name: "b.csv", status: "failed" },
        { id: "c", file_name: "c.csv", status: "completed" },
      ],
    });
    expect(actions.map((a) => a.key)).toEqual(["import-f", "inbox", "import-v"]);
    expect(actions[1]?.title).toBe("1 comunicado pede sua confirmação");
    expect(kpis[0]).toMatchObject({ value: 1, hint: "1 aguardando confirmação" });
  });

  it("caixa só com não lidos vira informação; vazia não aparece", () => {
    expect(
      buildDashboard({ today: TODAY, inbox: { unread: 2, pending_ack: 0 } }).actions[0],
    ).toMatchObject({ tone: "info", title: "2 comunicados não lidos" });
    expect(buildDashboard({ today: TODAY, inbox: { unread: 0, pending_ack: 0 } }).actions).toEqual(
      [],
    );
  });

  it("aponta matrículas pendentes", () => {
    const { actions } = buildDashboard({
      today: TODAY,
      pendingEnrollments: { ...SCHOOL, pending: 2 },
    });
    expect(actions[0]).toMatchObject({
      key: "enrollments-pending",
      title: "2 matrículas pendentes de efetivação",
    });
    const none = { ...SCHOOL, pending: 0 };
    expect(buildDashboard({ today: TODAY, pendingEnrollments: none }).actions).toEqual([]);
  });

  it("conta alunos, turmas e professores", () => {
    const { kpis } = buildDashboard({
      today: TODAY,
      pendingEnrollments: { ...SCHOOL, pending: 0 },
      teachers: 7,
    });
    expect(kpis.map((k) => [k.label, k.value, k.hint])).toEqual([
      ["Alunos matriculados", 50, "Nos períodos em andamento"],
      ["Turmas com alunos", 2, "Média de 25 por turma"],
      ["Professores", 7, "Cadastrados na instituição"],
    ]);
    const empty = { ...SCHOOL, active_students: 0, active_class_groups: 0, pending: 0 };
    expect(buildDashboard({ today: TODAY, pendingEnrollments: empty }).kpis[1]?.hint).toBe(
      "Nenhuma ainda",
    );
  });

  it("lista eventos dos próximos dias em ordem", () => {
    const base = { kind: "event", suspends_classes: false };
    const { upcoming, kpis } = buildDashboard({
      today: TODAY,
      events: [
        {
          ...base,
          id: "b",
          title: "B",
          start_date: "2026-12-25",
          end_date: "2026-12-25",
          suspends_classes: true,
        },
        { ...base, id: "a", title: "A", start_date: "2026-12-19", end_date: "2026-12-22" },
        { ...base, id: "old", title: "Old", start_date: "2026-12-01", end_date: "2026-12-02" },
        { ...base, id: "far", title: "Far", start_date: "2027-03-01", end_date: "2027-03-01" },
      ],
    });
    expect(upcoming.map((e) => e.id)).toEqual(["a", "b"]);
    expect(kpis[0]).toMatchObject({ value: 2, hint: "1 suspende aulas" });
  });
});

describe("HomeDashboard", () => {
  it("mostra pendências, indicadores, eventos e fontes indisponíveis", () => {
    const dashboard = buildDashboard({
      today: TODAY,
      imports: [{ id: "v", file_name: "a.csv", status: "validated" }],
      events: [
        {
          id: "e",
          title: "Recesso",
          kind: "recess",
          start_date: "2026-12-23",
          end_date: "2026-12-31",
          suspends_classes: true,
        },
      ],
    });
    render(
      <HomeDashboard dashboard={dashboard} today={TODAY} unavailable={["períodos"]} showEvents />,
    );
    expect(screen.getByText("Importação aguardando confirmação: a.csv")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Conferir lote/ })).toHaveAttribute(
      "href",
      "/app/importacao/v",
    );
    expect(screen.getByRole("list", { name: "Indicadores" })).toBeInTheDocument();
    expect(screen.getByText("Recesso")).toBeInTheDocument();
    expect(screen.getByText("Sem aula")).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("períodos");
  });

  it("sem pendências e sem calendário mostra o estado em dia", () => {
    render(
      <HomeDashboard
        dashboard={{ actions: [], kpis: [], upcoming: [] }}
        today={TODAY}
        unavailable={[]}
        showEvents={false}
      />,
    );
    expect(screen.getByText("Tudo em dia. Bom trabalho!")).toBeInTheDocument();
    expect(screen.queryByText("Próximos eventos")).not.toBeInTheDocument();
    expect(screen.queryByRole("list", { name: "Indicadores" })).not.toBeInTheDocument();
  });

  it("lista evento de um dia só e calendário vazio", () => {
    const { rerender } = render(
      <HomeDashboard
        dashboard={{
          actions: [],
          kpis: [],
          upcoming: [
            {
              id: "x",
              title: "Conselho",
              kind: "event",
              start_date: TODAY,
              end_date: TODAY,
              suspends_classes: false,
            },
          ],
        }}
        today={TODAY}
        unavailable={[]}
        showEvents
      />,
    );
    expect(screen.getByText(/Hoje/)).toBeInTheDocument();
    rerender(
      <HomeDashboard
        dashboard={{ actions: [], kpis: [], upcoming: [] }}
        today={TODAY}
        unavailable={[]}
        showEvents
      />,
    );
    expect(screen.getByText("Nenhum evento no período.")).toBeInTheDocument();
  });
});
