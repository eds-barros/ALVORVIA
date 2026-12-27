import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ExportButtons } from "@/components/reports/export-buttons";
import { ReportList, type ReportListProps } from "@/components/reports/report-list";
import { BACKOFFICE_NAV, accessContext, visibleNavItems } from "@/lib/navigation";
import { canExport, monthRange, type ReportPeriod } from "@/lib/reports";
import { axeViolations, formatViolations } from "@/test/axe";
import { jsonResponse } from "@/test/jwt";

const urls: string[] = [];
let respond: () => Response;
beforeEach(() => {
  urls.length = 0;
  // Arquivo vazio: o download termina sem criar um link, que o jsdom não sabe abrir.
  respond = () => new Response(new Blob([]), { status: 200 });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) => {
      urls.push(url);
      return respond();
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

const period = (over: Partial<ReportPeriod> = {}): ReportPeriod => ({
  id: "p1",
  name: "Ano letivo 2026",
  unit_name: "Sede",
  class_groups: [{ id: "g1", name: "1º A" }],
  stages: [{ id: "s1", name: "1º bimestre" }],
  ...over,
});

function setup(props: Partial<ReportListProps> = {}) {
  return render(
    <ReportList
      studentPeriods={[period(), period({ id: "p2", unit_name: "Norte", class_groups: [] })]}
      classPeriods={[period()]}
      financeUnits={[
        { id: "u1", name: "Sede" },
        { id: "u2", name: "Norte" },
      ]}
      delinquency
      installments
      payables
      today="2027-02-10"
      {...props}
    />,
  );
}
const report = (name: string) => within(screen.getByRole("region", { name }));

describe("ReportList", () => {
  it("exporta a lista de alunos com o período, a turma e a situação", async () => {
    const user = userEvent.setup();
    const { container } = setup();
    expect(formatViolations(await axeViolations(container))).toBe("");
    const list = report("Lista de alunos");
    await user.selectOptions(list.getByLabelText("Turma"), "1º A");
    await user.selectOptions(list.getByLabelText("Matrículas"), "Todas");
    await user.click(list.getByRole("button", { name: "Excel: exportar Lista de alunos" }));
    await waitFor(() => expect(urls).toHaveLength(1));
    expect(urls[0]).toBe(
      "/api/bff/enrollment/reports/students?academic_period_id=p1&class_group_id=g1&status=all&file_format=xlsx",
    );
    // Com mais de uma unidade, o período traz o nome dela; trocar de período limpa a turma.
    await user.selectOptions(list.getByLabelText("Período letivo"), "Ano letivo 2026 · Norte");
    expect(list.getByLabelText("Turma")).toHaveValue("");
  });

  it("só exporta frequência e notas depois de escolher a turma", async () => {
    const user = userEvent.setup();
    setup();
    const grades = report("Ata de notas");
    const pdf = grades.getByRole("button", { name: "PDF: exportar Ata de notas" });
    expect(pdf).toBeDisabled();
    expect(grades.getByText("Escolha a turma para exportar.")).toBeInTheDocument();
    await user.selectOptions(grades.getByLabelText("Turma"), "1º A");
    await user.selectOptions(grades.getByLabelText("Notas de"), "1º bimestre");
    await user.click(pdf);
    await waitFor(() => expect(urls).toHaveLength(1));
    expect(urls[0]).toBe("/api/bff/academic/reports/classes/g1/grades?stage_id=s1&file_format=pdf");
    const frequency = report("Frequência por turma");
    await user.selectOptions(frequency.getByLabelText("Turma"), "1º A");
    await user.click(frequency.getByRole("button", { name: /^Excel/ }));
    await waitFor(() => expect(urls).toHaveLength(2));
    expect(urls[1]).toBe("/api/bff/academic/reports/classes/g1/frequency?file_format=xlsx");
  });

  it("parcelas vêm com o mês corrente e recusam período invertido", async () => {
    const user = userEvent.setup();
    setup();
    const rows = report("Parcelas por período");
    expect(rows.getByLabelText("Vence até")).toHaveValue("2027-02-28");
    await user.selectOptions(rows.getByLabelText("Unidade"), "Norte");
    await user.selectOptions(rows.getByLabelText("Situação"), "Vencidas");
    await user.click(rows.getByRole("button", { name: /^Excel/ }));
    await waitFor(() => expect(urls).toHaveLength(1));
    expect(urls[0]).toBe(
      "/api/bff/finance/reports/installments?unit=u2&status=overdue&due_from=2027-02-01&due_to=2027-02-28&file_format=xlsx",
    );
    await user.clear(rows.getByLabelText("Vence de"));
    await user.type(rows.getByLabelText("Vence de"), "2027-03-01");
    expect(rows.getByRole("button", { name: /^Excel/ })).toBeDisabled();
    expect(rows.getByText(/igual ou posterior/)).toBeInTheDocument();
  });

  it("mostra só os relatórios do perfil e explica a falta de turmas", async () => {
    const user = userEvent.setup();
    setup({
      studentPeriods: [],
      classPeriods: undefined,
      financeUnits: [{ id: "u1", name: "Sede" }],
      installments: false,
    });
    expect(screen.getByText(/Nenhuma turma nas unidades/)).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Parcelas por período" })).toBeNull();
    const debtors = report("Inadimplência");
    expect(debtors.queryByLabelText("Unidade")).toBeNull();
    await user.click(debtors.getByRole("button", { name: /^PDF/ }));
    await waitFor(() =>
      expect(urls[0]).toBe("/api/bff/finance/reports/delinquency?file_format=pdf"),
    );
  });
});

describe("ExportButtons", () => {
  it("mostra o motivo quando a API recusa", async () => {
    const user = userEvent.setup();
    const detail = "O relatório passa do limite de 1.500 linhas.";
    respond = () =>
      jsonResponse(
        { type: "about:blank", title: "x", status: 409, code: "report_too_large", detail },
        409,
      );
    render(<ExportButtons path="x/y" report="Parcelas" />);
    await user.click(screen.getByRole("button", { name: "PDF: exportar Parcelas" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(detail);
  });
});

describe("permissões", () => {
  const director = {
    modules: ["finance"],
    permissions: ["finance.report.export", "finance.delinquency.view"],
  };

  it("exige a exportação e a consulta, com o módulo contratado", () => {
    expect(canExport(director, "delinquency")).toBe(true);
    expect(canExport(director, "installments")).toBe(false);
    expect(canExport({ ...director, modules: [] }, "delinquency")).toBe(false);
  });

  it("o menu aparece para quem exporta ao menos um relatório", () => {
    const ids = (permissions: string[], modules: string[]) =>
      visibleNavItems(BACKOFFICE_NAV, accessContext(permissions, modules)).map((i) => i.id);
    expect(ids(director.permissions, director.modules)).toContain("reports");
    expect(ids(["finance.report.export"], ["finance"])).not.toContain("reports");
    expect(ids(director.permissions, [])).not.toContain("reports");
  });

  it("calcula o mês da data", () => {
    expect(monthRange("2028-02-29")).toEqual({ from: "2028-02-01", to: "2028-02-29" });
    expect(monthRange("2027-12-05")).toEqual({ from: "2027-12-01", to: "2027-12-31" });
  });
});
