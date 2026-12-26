import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { InstallmentTable } from "@/components/finance/installment-table";
import { PendingEnrollments } from "@/components/finance/pending-enrollments";
import { PlanForm } from "@/components/finance/plan-form";
import { Pagination } from "@/components/ui/pagination";
import { buildDashboard } from "@/lib/dashboard";
import {
  formatMonth,
  installmentStatus,
  moneyInput,
  type Installment,
  type PaymentPlan,
  type PendingList,
  type PlanOptions,
} from "@/lib/finance";
import { axeViolations, formatViolations } from "@/test/axe";
import { jsonResponse } from "@/test/jwt";
import { routerMock } from "@/test/mocks/next-navigation";

const calls: { url: string; method: string; body: string }[] = [];
let respond: (method: string, url: string) => Response;
beforeEach(() => {
  calls.length = 0;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      const method = init?.method ?? "GET";
      calls.push({ url, method, body: String(init?.body ?? "") });
      return respond(method, url);
    }),
  );
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const problem = (detail: string, errors?: Record<string, string[]>) =>
  jsonResponse({ type: "about:blank", title: "x", status: 422, code: "x", detail, errors }, 422);
const lastBody = () => JSON.parse(calls.at(-1)!.body) as Record<string, unknown>;

const installment = (over: Partial<Installment> = {}): Installment => ({
  id: "i1",
  enrollment_id: "e1",
  student_name: "Lia Souza",
  registration_number: "2027001",
  payer_name: "Rita Souza",
  unit_name: "Sede",
  plan_name: "Anual",
  sequence: 3,
  installments_count: 12,
  description: "",
  competence: "2027-03-01",
  due_date: "2027-03-10",
  original_amount: "833.33",
  amount: "833.33",
  discount_amount: "0.00",
  net_amount: "833.33",
  due_today: "833.33",
  paid_on: null,
  paid_amount: null,
  needs_review: false,
  can_receive: false,
  can_reverse: false,
  charge: null,
  can_charge: false,
  status: "open",
  is_overdue: false,
  cancel_label: "",
  cancel_reason: "",
  can_manage: true,
  ...over,
});

describe("lib/finance", () => {
  it("aceita valores no formato brasileiro e no da API", () => {
    expect(moneyInput("R$ 12.345,60")).toBe("12345.60");
    expect(moneyInput("10.000")).toBe("10000");
    expect(moneyInput("1500.50")).toBe("1500.50");
    expect(moneyInput("abc")).toBe("abc");
  });

  it("descreve a situação e o mês", () => {
    expect(installmentStatus({ status: "open", is_overdue: true }).label).toBe("Vencida");
    expect(installmentStatus({ status: "cancelled", is_overdue: false }).label).toBe("Cancelada");
    expect(formatMonth("2027-03-01")).toBe("03/2027");
    expect(formatMonth("")).toBe("—");
  });

  it("matrículas sem parcelas entram nas pendências do início", () => {
    const build = (unbilled: { total: number; ready_total: number } | null) =>
      buildDashboard({ today: "2027-03-01", unbilled }).actions;
    expect(build({ total: 3, ready_total: 1 })[0]).toMatchObject({
      title: "3 matrículas sem parcelas",
      detail: "1 já tem plano e pode gerar a cobrança.",
      href: "/app/financeiro/pendentes",
    });
    expect(build({ total: 1, ready_total: 0 })[0]!.detail).toContain("criar o plano");
    expect(build({ total: 0, ready_total: 0 })).toEqual([]);
    expect(build(null)).toEqual([]);
  });
});

describe("InstallmentTable", () => {
  it("mostra valor original, motivo do cancelamento e ações só no que pode mudar", async () => {
    const { container } = render(
      <InstallmentTable
        showStudent
        linkEnrollment
        items={[
          installment({ amount: "400.00", net_amount: "400.00", due_today: "400.00" }),
          installment({
            id: "i2",
            sequence: 4,
            status: "cancelled",
            cancel_label: "Financeiro",
            cancel_reason: "Acordo",
            can_manage: false,
          }),
        ]}
      />,
    );
    const rows = screen.getAllByRole("row");
    expect(within(rows[1]!).getByText(/Original:/)).toHaveTextContent("833,33");
    expect(within(rows[1]!).getByRole("link")).toHaveAttribute("href", "/app/matriculas/e1");
    expect(within(rows[2]!).getByText("Financeiro: Acordo")).toBeInTheDocument();
    expect(within(rows[2]!).queryByRole("button")).toBeNull();
    const violations = await axeViolations(container);
    expect(violations, formatViolations(violations)).toEqual([]);
  });

  it("cancela com motivo e mostra a recusa da API", async () => {
    const user = userEvent.setup();
    respond = () => problem("Só parcelas em aberto podem mudar.");
    render(<InstallmentTable items={[installment()]} />);
    await user.click(screen.getByRole("button", { name: /^Cancelar a parcela 3/ }));
    const dialog = screen.getByRole("alertdialog");
    const confirm = within(dialog).getByRole("button", { name: "Cancelar a parcela" });
    expect(confirm).toBeDisabled();
    await user.type(within(dialog).getByLabelText("Motivo"), "Bolsa integral");
    await user.click(confirm);
    expect(await within(dialog).findByText(/Só parcelas em aberto/)).toBeInTheDocument();
    expect(calls.at(-1)!.url).toContain("finance/installments/i1/cancel");

    respond = () => jsonResponse(installment({ status: "cancelled" }));
    await user.click(confirm);
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(lastBody()).toEqual({ reason: "Bolsa integral" });
  });

  it("muda o vencimento", async () => {
    const user = userEvent.setup();
    respond = () => jsonResponse(installment());
    render(<InstallmentTable items={[installment({ due_date: "2099-03-10" })]} />);
    await user.click(screen.getByRole("button", { name: /^Mudar o vencimento/ }));
    expect(screen.getByLabelText("Novo vencimento")).toHaveValue("2099-03-10");
    await user.type(screen.getByLabelText("Motivo"), "Pedido");
    await user.click(screen.getByRole("button", { name: "Salvar" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(lastBody()).toEqual({ due_date: "2099-03-10", reason: "Pedido" });
  });
});

describe("PendingEnrollments", () => {
  const row = (id: string, name: string, has_plan: boolean): PendingList["items"][number] => ({
    enrollment_id: id,
    student_name: name,
    registration_number: "1",
    unit_name: "Sede",
    period_name: "2027",
    level_name: "1º ano",
    confirmed_on: "2027-02-01",
    has_plan,
  });
  const data: PendingList = {
    total: 5,
    ready_total: 2,
    can_manage: true,
    items: [row("a", "Ana", true), row("b", "Bia", true), row("c", "Caio", false)],
  };

  it("gera só para as selecionadas que têm plano", async () => {
    const user = userEvent.setup();
    respond = () => jsonResponse({ generated: 1, skipped: 1 });
    const { container } = render(<PendingEnrollments data={data} month="2027-03" />);
    expect(screen.getByRole("checkbox", { name: "Selecionar Caio" })).toBeDisabled();
    expect(screen.getByText(/Mostrando 3 de 5/)).toBeInTheDocument();
    await user.click(screen.getByRole("checkbox", { name: /Selecionar todas/ }));
    await user.click(screen.getByRole("button", { name: "Gerar parcelas (2)" }));
    expect(await screen.findByText("Parcelas geradas para 1 matrícula(s)")).toBeInTheDocument();
    expect(screen.getByText(/1 ficaram sem parcelas/)).toBeInTheDocument();
    expect(lastBody()).toEqual({ enrollment_ids: ["a", "b"], start_month: "2027-03-01" });
    const violations = await axeViolations(container);
    expect(violations, formatViolations(violations)).toEqual([]);

    respond = () => problem("Matrícula não encontrada.");
    await user.click(screen.getByRole("checkbox", { name: "Selecionar Bia" }));
    await user.clear(screen.getByLabelText(/Cobrar a partir de/));
    await user.click(screen.getByRole("button", { name: "Gerar parcelas (1)" }));
    expect(await screen.findByText("Matrícula não encontrada.")).toBeInTheDocument();
    expect(lastBody()).toEqual({ enrollment_ids: ["a"], start_month: null });
  });

  it("a Secretaria só consulta", () => {
    render(<PendingEnrollments data={{ ...data, can_manage: false }} month="2027-03" />);
    expect(screen.queryByRole("checkbox")).toBeNull();
    expect(screen.queryByRole("button")).toBeNull();
  });
});

describe("PlanForm", () => {
  const options: PlanOptions = {
    units: [{ id: "u1", name: "Sede" }],
    periods: [{ id: "p1", name: "Ano 2027", unit_id: "u1", start_date: "2027-02-01" }],
    curricula: [{ id: "c1", name: "Fundamental", levels: [{ id: "l1", name: "1º ano" }] }],
  };
  const plan: PaymentPlan = {
    id: "pl1",
    unit_id: "u1",
    unit_name: "Sede",
    academic_period_id: "old",
    period_name: "Ano 2026",
    name: "Anual",
    total_amount: "10000.00",
    installments_count: 12,
    installment_amount: "833.33",
    first_month: "2026-01-01",
    due_day: 10,
    first_on_enrollment: false,
    late_entry: "remaining",
    exit_policy: "cancel_future",
    lock_policy: "keep",
    late_fee_pct: "2.00",
    late_interest_pct: "1.00",
    punctuality_pct: "0.00",
    stacking: "highest",
    is_active: true,
    is_option: false,
    is_in_use: false,
    levels: [{ id: "l1", name: "1º ano" }],
  };

  it("simula e cria", async () => {
    const user = userEvent.setup();
    const push = vi.spyOn(routerMock, "push");
    respond = (_, url) =>
      url.includes("preview")
        ? jsonResponse([
            { sequence: 1, competence: "2027-02-01", due_date: "2027-02-10", amount: "833.33" },
          ])
        : jsonResponse(plan, 201);
    const { container } = render(<PlanForm options={options} />);
    await user.type(screen.getByLabelText("Nome"), "Anual 12x");
    await user.selectOptions(screen.getByLabelText("Período letivo"), "p1");
    expect(screen.getByLabelText("Mês da primeira parcela")).toHaveValue("2027-02");
    await user.type(screen.getByLabelText("Valor total (R$)"), "10.000,00");
    await user.click(screen.getByRole("button", { name: "Simular parcelas" }));
    const table = await screen.findByRole("table", { name: "Simulação das parcelas" });
    expect(within(table).getByText("10/02/2027")).toBeInTheDocument();
    const violations = await axeViolations(container);
    expect(violations, formatViolations(violations)).toEqual([]);

    // Mudar as condições invalida a simulação.
    await user.selectOptions(screen.getByLabelText("No trancamento"), "prorate");
    expect(screen.queryByRole("table")).toBeNull();
    await user.click(screen.getByRole("checkbox", { name: /primeira parcela vence/ }));
    await user.selectOptions(screen.getByLabelText("Uso do plano"), "option");
    expect(screen.getByText(/só vale se for escolhido/)).toBeInTheDocument();
    const punctuality = screen.getByLabelText("Desconto de pontualidade (%)");
    await user.clear(punctuality);
    await user.type(punctuality, "5,5");
    await user.selectOptions(screen.getByLabelText(/Com mais de uma bolsa/), "cascade");
    await user.click(screen.getByRole("checkbox", { name: "Fundamental: 1º ano" }));
    await user.click(screen.getByRole("button", { name: "Salvar" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/app/financeiro/planos"));
    expect(lastBody()).toMatchObject({
      name: "Anual 12x",
      unit_id: "u1",
      academic_period_id: "p1",
      total_amount: "10000.00",
      installments_count: 12,
      first_month: "2027-02-01",
      due_day: 10,
      lock_policy: "prorate",
      late_fee_pct: "2",
      late_interest_pct: "1",
      punctuality_pct: "5.5",
      stacking: "cascade",
      first_on_enrollment: true,
      is_option: true,
      level_ids: ["l1"],
    });
  });

  it("mostra os erros por campo e exclui o plano sem uso", async () => {
    const user = userEvent.setup();
    const push = vi.spyOn(routerMock, "push");
    respond = () => problem("Dados inválidos.", { level_ids: ["Escolha ao menos uma série."] });
    render(<PlanForm plan={plan} options={options} />);
    // O período encerrado não vem nas opções, mas segue visível no plano.
    expect(screen.getByRole("option", { name: "Ano 2026" })).toBeInTheDocument();
    await user.click(screen.getByRole("checkbox", { name: "Fundamental: 1º ano" }));
    await user.click(screen.getByRole("button", { name: "Salvar" }));
    expect(await screen.findByText("Escolha ao menos uma série.")).toBeInTheDocument();
    expect(calls.at(-1)!.method).toBe("PUT");

    respond = () => new Response(null, { status: 204 });
    await user.click(screen.getByRole("button", { name: "Excluir" }));
    await user.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Excluir" }),
    );
    await waitFor(() => expect(push).toHaveBeenCalledWith("/app/financeiro/planos"));
    expect(calls.at(-1)!.method).toBe("DELETE");
  });

  it("trava as condições do plano em uso", () => {
    render(<PlanForm plan={{ ...plan, is_in_use: true }} options={options} />);
    expect(screen.getByLabelText("Valor total (R$)")).toBeDisabled();
    expect(screen.getByLabelText("No trancamento")).toBeDisabled();
    expect(screen.getByLabelText("Multa por atraso (%)")).toBeDisabled();
    expect(screen.getByLabelText("Nome")).toBeEnabled();
    expect(screen.getByLabelText("Uso do plano")).toBeEnabled();
    expect(screen.queryByRole("button", { name: "Excluir" })).toBeNull();
  });
});

describe("Pagination", () => {
  const href = (n: number) => `/x?page=${n}`;
  it("some com uma página só e mostra os vizinhos", () => {
    const { rerender, container } = render(
      <Pagination page={1} pageSize={25} total={25} href={href} />,
    );
    expect(container).toBeEmptyDOMElement();
    rerender(<Pagination page={2} pageSize={25} total={60} href={href} />);
    expect(screen.getByText("Página 2 de 3 · 60 registros")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Anterior" })).toHaveAttribute("href", "/x?page=1");
    expect(screen.getByRole("link", { name: "Próxima" })).toHaveAttribute("href", "/x?page=3");
  });
});
