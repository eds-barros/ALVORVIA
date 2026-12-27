import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { CashFlowChart, CashFlowTable, ExpensesByCategory } from "@/components/finance/cash-flow";
import { PayableDialog } from "@/components/finance/payable-form";
import { ExpenseCategories, Suppliers } from "@/components/finance/payable-registers";
import { PayableTable } from "@/components/finance/payable-table";
import { buildDashboard } from "@/lib/dashboard";
import {
  formatDocument,
  payableStatus,
  type CashFlow,
  type Payable,
  type PayableOptions,
} from "@/lib/payables";
import { axeViolations, formatViolations } from "@/test/axe";
import { jsonResponse } from "@/test/jwt";

const calls: { url: string; method: string; body: Record<string, unknown> }[] = [];
let respond: () => Response;
beforeEach(() => {
  calls.length = 0;
  respond = () => jsonResponse({});
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      calls.push({ url, method: init?.method ?? "GET", body: JSON.parse(String(init?.body)) });
      return respond();
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

const problem = (code: string, detail: string, status = 409) =>
  jsonResponse({ type: "about:blank", title: "x", status, code, detail }, status);
async function expectAccessible(node: Element) {
  expect(formatViolations(await axeViolations(node))).toBe("");
}

const payable = (over: Partial<Payable> = {}): Payable => ({
  id: "p1",
  unit_id: "u1",
  unit_name: "Sede",
  supplier_id: "s1",
  supplier_name: "Papelaria Central",
  category_id: "c1",
  category_name: "Material",
  description: "Papel sulfite",
  document_number: "NF 10",
  competence: "2027-03-01",
  due_date: "2027-03-10",
  amount: "400.00",
  status: "open",
  is_overdue: false,
  sequence: 1,
  series_count: 1,
  series_total: null,
  status_reason: "",
  requested_by_name: "Ana Lima",
  decided_by_name: "",
  paid_on: null,
  paid_amount: null,
  can_edit: false,
  can_pay: false,
  can_reverse: false,
  can_decide: false,
  ...over,
});
const options: PayableOptions = {
  units: [{ id: "u1", name: "Sede", approval_limit: "1000.00" }],
  suppliers: [{ id: "s1", name: "Papelaria Central" }],
  categories: [{ id: "c1", name: "Material" }],
};

describe("lançamento", () => {
  it("lança uma série e confirma o documento repetido", async () => {
    const user = userEvent.setup();
    render(<PayableDialog options={options} />);
    await user.click(screen.getByRole("button", { name: "Nova conta" }));
    const dialog = within(screen.getByRole("dialog"));
    expect(dialog.getByText(/passa de R\$\s1\.000,00/)).toBeInTheDocument();
    await user.type(dialog.getByLabelText("Descrição"), "Papel");
    await user.selectOptions(dialog.getByLabelText("Fornecedor"), "s1");
    await user.selectOptions(dialog.getByLabelText("Categoria"), "c1");
    await user.type(dialog.getByLabelText("Valor (R$)"), "1.200,50");
    await user.type(dialog.getByLabelText("Vencimento"), "2027-03-10");
    await user.clear(dialog.getByLabelText("Quantos meses"));
    await user.type(dialog.getByLabelText("Quantos meses"), "3");
    expect(dialog.getByLabelText("Primeiro vencimento")).toHaveValue("2027-03-10");
    await user.selectOptions(dialog.getByLabelText("Como lançar os meses"), "split");
    await expectAccessible(screen.getByRole("dialog"));
    respond = () => problem("duplicate_document", "Já existe uma conta com este número.");
    await user.click(dialog.getByRole("button", { name: "Salvar" }));
    const confirm = await dialog.findByLabelText(/salvar mesmo assim/);
    expect(calls[0]!.body).toMatchObject({
      unit_id: "u1",
      amount: "1200.50",
      competence: null,
      count: 3,
      mode: "split",
      confirm_duplicate: false,
    });
    respond = () => jsonResponse([payable()], 201);
    await user.click(confirm);
    await user.click(dialog.getByRole("button", { name: "Salvar" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(calls[1]!.body).toMatchObject({ confirm_duplicate: true, description: "Papel" });
  });

  it("avisa o que falta cadastrar e mantém o cadastro inativo da conta", async () => {
    const user = userEvent.setup();
    const empty = { ...options, suppliers: [], categories: [] };
    const { unmount } = render(<PayableDialog options={empty} />);
    await user.click(screen.getByRole("button", { name: "Nova conta" }));
    expect(screen.getByText("Cadastre antes um fornecedor e uma categoria")).toBeInTheDocument();
    unmount();
    render(<PayableDialog options={empty} item={payable()} />);
    await user.click(screen.getByRole("button", { name: /^Editar Papel sulfite/ }));
    expect(screen.getByLabelText("Fornecedor")).toHaveValue("s1");
    expect(screen.queryByLabelText("Quantos meses")).toBeNull();
    await user.click(screen.getByRole("button", { name: "Salvar" }));
    await waitFor(() => expect(calls[0]?.method).toBe("PUT"));
    expect(calls[0]!.body).toMatchObject({ amount: "400.00", competence: "2027-03-01" });
  });
});

describe("ações da conta", () => {
  it("registra o pagamento com desconto e multa", async () => {
    const user = userEvent.setup();
    const { container } = render(<PayableTable items={[payable({ can_pay: true })]} />);
    await expectAccessible(container);
    await user.click(screen.getByRole("button", { name: /^Registrar pagamento/ }));
    const dialog = within(screen.getByRole("alertdialog"));
    const confirm = dialog.getByRole("button", { name: "Registrar" });
    expect(confirm).toBeDisabled();
    await user.selectOptions(dialog.getByLabelText("Forma"), "pix");
    await user.type(dialog.getByLabelText(/^Desconto/), "10");
    await user.type(dialog.getByLabelText(/^Multa e juros/), "2,50");
    expect(dialog.getByText("Total pago").parentElement).toHaveTextContent("392,50");
    await expectAccessible(screen.getByRole("alertdialog"));
    await user.click(confirm);
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(calls[0]!.url).toContain("finance/payables/p1/payment");
    expect(calls[0]!.body).toMatchObject({
      expected_amount: "400.00",
      discount_amount: "10",
      charges_amount: "2.50",
    });
  });

  it("a Direção decide o lançamento inteiro pelo total mostrado", async () => {
    const user = userEvent.setup();
    const item = payable({
      status: "pending",
      can_decide: true,
      series_count: 3,
      series_total: "1200.00",
    });
    render(<PayableTable items={[item]} />);
    expect(screen.getByText(/Total:/)).toHaveTextContent("1.200,00");
    await user.click(screen.getByRole("button", { name: /^Aprovar/ }));
    let dialog = within(screen.getByRole("alertdialog"));
    expect(dialog.getByText(/soma R\$\s1\.200,00/)).toBeInTheDocument();
    respond = () => problem("amount_changed", "O valor do lançamento mudou.");
    await user.click(dialog.getByRole("button", { name: "Aprovar" }));
    expect(await dialog.findByText("O valor do lançamento mudou.")).toBeInTheDocument();
    expect(calls[0]!.body).toEqual({ approve: true, expected_total: "1200.00" });
    await user.click(dialog.getByRole("button", { name: "Voltar" }));
    respond = () => jsonResponse(item);
    await user.click(screen.getByRole("button", { name: /^Recusar/ }));
    dialog = within(screen.getByRole("alertdialog"));
    expect(dialog.getByRole("button", { name: "Recusar" })).toBeDisabled();
    await user.type(dialog.getByLabelText("Motivo"), "Sem orçamento");
    await user.click(dialog.getByRole("button", { name: "Recusar" }));
    await waitFor(() => expect(calls).toHaveLength(2));
    expect(calls[1]!.body).toMatchObject({ approve: false, reason: "Sem orçamento" });
  });

  it("cancela com as seguintes e estorna", async () => {
    const user = userEvent.setup();
    render(
      <PayableTable
        items={[
          payable({ can_edit: true, series_count: 4, sequence: 2 }),
          payable({ id: "p2", status: "paid", can_reverse: true, paid_amount: "400.00" }),
        ]}
      />,
    );
    await user.click(screen.getByRole("button", { name: /^Cancelar Papel/ }));
    await user.type(screen.getByLabelText("Motivo"), "Contrato encerrado");
    await user.click(screen.getByLabelText(/contas seguintes/));
    await user.click(screen.getByRole("button", { name: "Cancelar a conta" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(calls[0]!.body).toEqual({ reason: "Contrato encerrado", include_next: true });
    await user.click(screen.getByRole("button", { name: /^Estornar/ }));
    await user.type(screen.getByLabelText("Motivo"), "Errado");
    await user.click(screen.getByRole("button", { name: "Estornar" }));
    await waitFor(() => expect(calls[1]?.url).toContain("finance/payables/p2/reversal"));
  });

  it("não mostra ações a quem só consulta e descreve cada situação", () => {
    const states = ["pending", "open", "paid", "rejected", "cancelled"] as const;
    render(
      <PayableTable
        items={states.map((status) => payable({ id: status, status, status_reason: "Motivo X" }))}
      />,
    );
    expect(screen.queryByText("Ações")).toBeNull();
    expect(screen.getAllByText("Motivo X")).toHaveLength(2);
    expect(states.map((status) => payableStatus({ status, is_overdue: true }).label)).toEqual([
      "Aguardando aprovação",
      "Vencida",
      "Paga",
      "Recusada",
      "Cancelada",
    ]);
  });
});

describe("cadastros", () => {
  const supplier = {
    id: "s1",
    name: "Papelaria Central",
    document: "11222333000181",
    email: "",
    phone: "",
    note: "",
    is_active: true,
  };

  it("cria e altera fornecedores", async () => {
    const user = userEvent.setup();
    const { container } = render(<Suppliers items={[supplier]} canManage />);
    expect(screen.getByText("11.222.333/0001-81")).toBeInTheDocument();
    await expectAccessible(container);
    await user.click(screen.getByRole("button", { name: "Novo fornecedor" }));
    await user.type(screen.getByLabelText("Nome ou razão social"), "Energia");
    respond = () =>
      jsonResponse(
        {
          type: "about:blank",
          title: "x",
          status: 422,
          code: "validation_error",
          detail: "Dados inválidos.",
          errors: { document: ["CNPJ ou CPF inválido."] },
        },
        422,
      );
    await user.click(screen.getByRole("button", { name: "Salvar" }));
    expect(await screen.findByText("CNPJ ou CPF inválido.")).toBeInTheDocument();
    expect(calls[0]!.body).toMatchObject({ name: "Energia", document: "", is_active: true });
    await user.click(screen.getByRole("button", { name: "Voltar" }));
    respond = () => jsonResponse(supplier);
    await user.click(screen.getByRole("button", { name: "Editar Papelaria Central" }));
    await user.click(screen.getByLabelText("Disponível para novas contas"));
    await user.click(screen.getByRole("button", { name: "Salvar" }));
    await waitFor(() => expect(calls[1]?.method).toBe("PUT"));
    expect(calls[1]!.body).toMatchObject({ is_active: false });
  });

  it("quem só consulta não vê os botões", () => {
    render(
      <>
        <Suppliers items={[]} canManage={false} />
        <ExpenseCategories
          items={[{ id: "c1", name: "Material", is_active: false }]}
          canManage={false}
        />
      </>,
    );
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.getByText("Inativo")).toBeInTheDocument();
    expect(formatDocument("52998224725")).toBe("529.982.247-25");
    expect(formatDocument("123")).toBe("123");
  });
});

describe("fluxo de caixa", () => {
  const months: CashFlow["months"] = [
    {
      month: "2027-02-01",
      received: "0.00",
      to_receive: "0.00",
      paid: "300.00",
      to_pay: "0.00",
      realized: "-300.00",
      projected: "-300.00",
    },
    {
      month: "2027-03-01",
      received: "1000.00",
      to_receive: "500.00",
      paid: "200.00",
      to_pay: "100.00",
      realized: "800.00",
      projected: "1200.00",
    },
  ];

  it("mostra os valores na tabela e marca o mês atual", async () => {
    const { container } = render(
      <>
        <CashFlowChart months={months} />
        <CashFlowTable months={months} currentMonth="2027-03" />
        <ExpensesByCategory
          items={[
            { name: "Aluguel", amount: "300.00" },
            { name: "Material", amount: "100.00" },
          ]}
        />
      </>,
    );
    const row = screen.getByRole("row", { name: /Mar\/27/ });
    expect(row).toHaveTextContent("Mês atual");
    expect(row).toHaveTextContent("1.200,00");
    expect(screen.getByRole("row", { name: /Fev\/27/ })).toHaveTextContent("-R$ 300,00");
    expect(screen.getByText("75%")).toBeInTheDocument();
    await expectAccessible(container);
  });
});

describe("painel de início", () => {
  it("chama a Direção para decidir e o Financeiro para as vencidas", () => {
    const { actions } = buildDashboard({
      today: "2027-03-01",
      payableRequests: [{ can_decide: true }, { can_decide: false }],
      overduePayables: { count: 2, amount: "870.00" },
    });
    expect(actions.map((a) => [a.key, a.title])).toEqual(
      expect.arrayContaining([
        ["payable-approvals", "1 conta aguardando aprovação"],
        ["payables-overdue", "2 contas a pagar vencidas"],
      ]),
    );
  });
});
