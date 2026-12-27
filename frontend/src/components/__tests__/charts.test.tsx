import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { AttendanceChart, PerformanceChart, RevenueChart } from "@/components/dashboard/charts";
import { RecentEnrollments } from "@/components/dashboard/recent-enrollments";
import type { components } from "@/lib/api/schema";
import { monthLabel, niceMax, share, shortMoney } from "@/lib/charts";
import { axeViolations, formatViolations } from "@/test/axe";

describe("contas dos gráficos", () => {
  it("arredonda o eixo e abrevia valores e meses", () => {
    expect([0, 385_770, 405_770, 950, 100].map(niceMax)).toEqual([4, 400_000, 500_000, 1000, 100]);
    expect([1_200_000, 250_000, 80].map(shortMoney)).toEqual(["R$ 1,2 mi", "R$ 250 mil", "R$ 80"]);
    expect(monthLabel("2026-12-01")).toBe("Dez/26");
    expect([share(1, 4), share(1, 0)]).toEqual([25, 0]);
  });
});

describe("PerformanceChart", () => {
  it("mostra a média e os alunos de cada faixa", async () => {
    const { baseElement } = render(
      <PerformanceChart data={{ average_pct: "71.5", students: 8, bands: [2, 4, 0, 2] }} />,
    );
    expect(screen.getByText("71,5%")).toBeInTheDocument();
    const rows = within(screen.getByRole("list", { name: "Alunos por faixa" })).getAllByRole(
      "listitem",
    );
    expect(rows.map((r) => r.querySelector("strong")?.textContent)).toEqual(["2", "4", "0", "2"]);
    expect(rows[1]).toHaveTextContent("50%");
    expect(baseElement.querySelectorAll("circle")).toHaveLength(3);
    const violations = await axeViolations(baseElement);
    expect(violations, formatViolations(violations)).toEqual([]);
  });

  it("sem etapa fechada explica o vazio", () => {
    render(<PerformanceChart data={{ average_pct: null, students: 0, bands: [0, 0, 0, 0] }} />);
    expect(screen.getByText(/Nenhuma etapa com nota/)).toBeInTheDocument();
  });
});

describe("RevenueChart", () => {
  const rows = [
    { month: "2026-11-01", expected: "1000.00", received: "-50.00" },
    { month: "2026-12-01", expected: "2000.00", received: "1500.00" },
  ];

  it("destaca o mês atual, troca ao apontar outro e oferece a tabela", () => {
    const { container } = render(<RevenueChart rows={rows} />);
    expect(screen.getByText("Recebido em Dez/26")).toBeInTheDocument();
    // O estorno maior que os pagamentos não desenha barra.
    expect(container.querySelectorAll("svg path[fill^='var(--chart']")).toHaveLength(3);
    const november = container.querySelectorAll("svg g rect")[0]?.parentElement as Element;
    fireEvent.pointerEnter(november);
    expect(screen.getByText("Recebido em Nov/26")).toBeInTheDocument();
    fireEvent.pointerLeave(november.closest("svg") as Element);
    expect(screen.getByText("Recebido em Dez/26")).toBeInTheDocument();
    expect(within(screen.getByRole("table")).getAllByRole("row")).toHaveLength(3);
  });

  it("sem parcelas explica o vazio", () => {
    render(<RevenueChart rows={[{ month: "2026-12-01", expected: "0", received: "0" }]} />);
    expect(screen.getByText(/Nenhuma parcela/)).toBeInTheDocument();
  });
});

describe("AttendanceChart", () => {
  it("separa presenças, faltas e justificadas", () => {
    render(
      <AttendanceChart
        data={{ attendance_pct: "92.5", given: "200", absent: "15", justified: "5" }}
      />,
    );
    expect(screen.getByText("92,5%")).toBeInTheDocument();
    expect(screen.getAllByRole("definition").map((d) => d.textContent)).toEqual(["185", "10", "5"]);
  });

  it("sem chamada explica o vazio", () => {
    render(
      <AttendanceChart data={{ attendance_pct: null, given: "0", absent: "0", justified: "0" }} />,
    );
    expect(screen.getByText(/Nenhuma chamada/)).toBeInTheDocument();
  });
});

describe("RecentEnrollments", () => {
  it("liga cada matrícula ao detalhe", () => {
    const row = {
      id: "m1",
      student_name: "Lia Souza",
      class_group_name: "1º A",
      status: "active",
      created_at: "2026-12-23T12:00:00Z",
    } as components["schemas"]["Enrollment"];
    const { rerender } = render(<RecentEnrollments rows={[row]} />);
    expect(screen.getByRole("link", { name: "Lia Souza" })).toHaveAttribute(
      "href",
      "/app/matriculas/m1",
    );
    expect(screen.getByText("Ativa")).toBeInTheDocument();
    rerender(<RecentEnrollments rows={[]} />);
    expect(screen.getByText("Nenhuma matrícula registrada.")).toBeInTheDocument();
  });
});
