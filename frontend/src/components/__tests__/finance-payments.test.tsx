import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { DiscountTypes } from "@/components/finance/discount-types";
import { DiscountDialog, DiscountList } from "@/components/finance/discounts";
import { InstallmentTable } from "@/components/finance/installment-table";
import { buildDashboard } from "@/lib/dashboard";
import {
  formatPercent,
  grantPeriod,
  installmentStatus,
  type DiscountGrant,
  type DiscountType,
  type Installment,
  type PaymentQuote,
} from "@/lib/finance";
import { axeViolations, formatViolations } from "@/test/axe";
import { jsonResponse } from "@/test/jwt";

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
afterEach(() => vi.unstubAllGlobals());

const problem = (detail: string, status = 422) =>
  jsonResponse({ type: "about:blank", title: "x", status, code: "x", detail }, status);
const sent = (method: string) => calls.filter((c) => c.method === method).at(-1)!;
const body = (method: string) => JSON.parse(sent(method).body) as Record<string, unknown>;
async function expectAccessible(node: Element) {
  const violations = await axeViolations(node);
  expect(violations, formatViolations(violations)).toEqual([]);
}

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
  original_amount: "1000.00",
  amount: "1000.00",
  discount_amount: "100.00",
  net_amount: "900.00",
  due_today: "927.00",
  paid_on: null,
  paid_amount: null,
  needs_review: false,
  status: "open",
  is_overdue: true,
  cancel_label: "",
  cancel_reason: "",
  can_manage: false,
  can_receive: true,
  can_reverse: false,
  charge: null,
  can_charge: false,
  ...over,
});

const late = {
  net: "900.00",
  punctuality: "0.00",
  fee: "18.00",
  interest: "9.00",
  total: "927.00",
} as PaymentQuote;

describe("pagamento", () => {
  it("mostra o valor de hoje e registra o total calculado pela API", async () => {
    const user = userEvent.setup();
    respond = (method) => (method === "GET" ? jsonResponse(late) : jsonResponse(installment()));
    render(<InstallmentTable items={[installment()]} />);
    expect(screen.getByText(/Hoje:/)).toHaveTextContent("927,00");
    expect(screen.getByText(/Original:/)).toHaveTextContent("1.000,00");
    await user.click(screen.getByRole("button", { name: /^Registrar pagamento da parcela 3/ }));
    const dialog = screen.getByRole("alertdialog");
    expect(await within(dialog).findByText("Multa")).toBeInTheDocument();
    const confirm = within(dialog).getByRole("button", { name: "Registrar" });
    expect(confirm).toBeDisabled();
    await user.selectOptions(within(dialog).getByLabelText("Forma"), "pix");
    await expectAccessible(dialog);
    await user.click(confirm);
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(sent("POST").url).toContain("finance/installments/i1/payment");
    expect(body("POST")).toMatchObject({
      method: "pix",
      expected_total: "927.00",
      waive_charges: false,
    });
  });

  it("dispensar multa e juros exige motivo", async () => {
    const user = userEvent.setup();
    respond = (method) => (method === "GET" ? jsonResponse(late) : jsonResponse(installment()));
    render(<InstallmentTable items={[installment()]} />);
    await user.click(screen.getByRole("button", { name: /^Registrar pagamento/ }));
    await user.click(await screen.findByRole("checkbox", { name: "Dispensar multa e juros" }));
    expect(screen.queryByText("Multa")).toBeNull();
    await user.selectOptions(screen.getByLabelText("Forma"), "cash");
    const confirm = screen.getByRole("button", { name: "Registrar" });
    expect(confirm).toBeDisabled();
    await user.type(screen.getByLabelText("Motivo da dispensa"), "Acordo");
    await user.click(confirm);
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(body("POST")).toMatchObject({
      expected_total: "900.00",
      waive_charges: true,
      note: "Acordo",
    });
  });

  it("recalcula ao mudar a data e quando o valor mudou no servidor", async () => {
    const user = userEvent.setup();
    respond = (method, url) =>
      method === "POST"
        ? problem("O valor da parcela mudou.", 409)
        : url.includes("2027-03-01")
          ? jsonResponse({
              ...late,
              punctuality: "45.00",
              fee: "0.00",
              interest: "0.00",
              total: "855.00",
            })
          : jsonResponse(late);
    render(<InstallmentTable items={[installment()]} />);
    await user.click(screen.getByRole("button", { name: /^Registrar pagamento/ }));
    fireEvent.change(screen.getByLabelText("Data do pagamento"), {
      target: { value: "2027-03-01" },
    });
    expect(await screen.findByText("Desconto de pontualidade")).toBeInTheDocument();
    expect(screen.queryByRole("checkbox")).toBeNull();
    await user.selectOptions(screen.getByLabelText("Forma"), "pix");
    const before = calls.filter((c) => c.method === "GET").length;
    await user.click(screen.getByRole("button", { name: "Registrar" }));
    expect(await screen.findByText("O valor da parcela mudou.")).toBeInTheDocument();
    await waitFor(() => expect(calls.filter((c) => c.method === "GET").length).toBe(before + 1));
  });

  it("mostra a recusa do cálculo", async () => {
    const user = userEvent.setup();
    respond = () => problem("Só parcelas em aberto podem ser pagas.");
    render(<InstallmentTable items={[installment()]} />);
    await user.click(screen.getByRole("button", { name: /^Registrar pagamento/ }));
    expect(await screen.findByText(/Só parcelas em aberto/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Registrar" })).toBeDisabled();
  });

  it("estorna com motivo e destaca a parcela a revisar", async () => {
    const user = userEvent.setup();
    respond = () => problem("Pagamento já estornado.", 409);
    const paid = installment({
      status: "paid",
      is_overdue: false,
      due_today: null,
      paid_on: "2027-03-09",
      paid_amount: "900.00",
      needs_review: true,
      can_receive: false,
      can_reverse: true,
    });
    const { container } = render(<InstallmentTable items={[paid]} />);
    expect(screen.getByText("Paga")).toBeInTheDocument();
    expect(screen.getByText("Revisar devolução")).toBeInTheDocument();
    expect(screen.getByText(/em 09\/03\/2027/)).toHaveTextContent("900,00");
    await expectAccessible(container);
    await user.click(screen.getByRole("button", { name: /^Estornar o pagamento/ }));
    const confirm = screen.getByRole("button", { name: "Estornar" });
    expect(confirm).toBeDisabled();
    await user.type(screen.getByLabelText("Motivo"), "Saída");
    await user.click(confirm);
    expect(await screen.findByText("Pagamento já estornado.")).toBeInTheDocument();
    respond = () => jsonResponse(paid);
    await user.click(confirm);
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(body("POST")).toEqual({ reason: "Saída" });
  });
});

const types: DiscountType[] = [
  {
    id: "t1",
    name: "Bolsa social",
    kind: "scholarship",
    default_percent: "50.00",
    is_active: true,
  },
  { id: "t2", name: "Irmãos", kind: "siblings", default_percent: "7.50", is_active: false },
];
const grant = (over: Partial<DiscountGrant> = {}): DiscountGrant =>
  ({
    id: "g1",
    enrollment_id: "e1",
    student_name: "Lia Souza",
    registration_number: "2027001",
    unit_name: "Sede",
    type_name: "Bolsa social",
    percent: "50.00",
    total_percent: "57.50",
    start_month: null,
    end_month: null,
    status: "pending",
    reason: "Renda familiar",
    requested_by_name: "Fábio",
    created_at: "2027-02-01T12:00:00Z",
    decision_reason: "",
    can_decide: true,
    can_revoke: false,
    ...over,
  }) as DiscountGrant;

describe("descontos", () => {
  it("formata percentual, período e situação", () => {
    expect(formatPercent("12.50")).toBe("12,5%");
    expect(formatPercent(null)).toBe("—");
    const period = (start_month: string | null, end_month: string | null) =>
      grantPeriod({ start_month, end_month });
    expect(period(null, null)).toBe("Todas as parcelas");
    expect(period("2027-03-01", null)).toBe("A partir de 03/2027");
    expect(period(null, "2027-06-01")).toBe("Até 06/2027");
    expect(period("2027-03-01", "2027-06-01")).toBe("03/2027 a 06/2027");
    expect(period("2027-03-01", "2027-02-01")).toBe("Nenhum mês");
    expect(installmentStatus({ status: "waived", is_overdue: false }).label).toBe("Isenta");
  });

  it("entra no início só para quem pode decidir", () => {
    const build = (discountRequests: { can_decide: boolean }[] | null) =>
      buildDashboard({ today: "2027-03-01", discountRequests }).actions;
    expect(build([{ can_decide: true }, { can_decide: false }])[0]).toMatchObject({
      title: "1 desconto aguardando aprovação",
      href: "/app/financeiro/descontos?status=pending",
    });
    expect(build([{ can_decide: false }])).toEqual([]);
    expect(build(null)).toEqual([]);
  });

  it("concede com o percentual sugerido e o período", async () => {
    const user = userEvent.setup();
    respond = () => problem("O aluno já tem este desconto.");
    render(<DiscountDialog enrollmentId="e1" types={types} limit="20.00" />);
    await user.click(screen.getByRole("button", { name: "Conceder desconto" }));
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText(/passarem de 20%/)).toBeInTheDocument();
    await user.selectOptions(within(dialog).getByLabelText("Tipo"), "t2");
    expect(within(dialog).getByLabelText("Percentual (%)")).toHaveValue("7,5");
    fireEvent.change(within(dialog).getByLabelText(/Do mês/), { target: { value: "2027-03" } });
    await user.type(within(dialog).getByLabelText("Justificativa"), "Dois irmãos");
    await expectAccessible(dialog);
    await user.click(within(dialog).getByRole("button", { name: "Conceder" }));
    expect(await within(dialog).findByText("O aluno já tem este desconto.")).toBeInTheDocument();
    respond = () => jsonResponse(grant(), 201);
    await user.click(within(dialog).getByRole("button", { name: "Conceder" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(sent("POST").url).toContain("finance/enrollments/e1/discounts");
    expect(body("POST")).toEqual({
      discount_type_id: "t2",
      percent: "7.5",
      start_month: "2027-03-01",
      end_month: null,
      reason: "Dois irmãos",
    });
  });

  it("orienta quando não há tipos", async () => {
    render(<DiscountDialog enrollmentId="e1" types={[]} limit="20.00" />);
    await userEvent.click(screen.getByRole("button", { name: "Conceder desconto" }));
    expect(screen.getByText("Nenhum tipo de desconto")).toBeInTheDocument();
  });

  it("a Direção aprova, ou recusa com motivo", async () => {
    const user = userEvent.setup();
    respond = () => problem("O desconto já foi decidido.", 409);
    const { container } = render(<DiscountList items={[grant()]} showStudent linkEnrollment />);
    expect(screen.getByText(/chegam a 57,5%/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Lia Souza" })).toHaveAttribute(
      "href",
      "/app/matriculas/e1",
    );
    await expectAccessible(container);
    await user.click(screen.getByRole("button", { name: "Aprovar" }));
    expect(await screen.findByText("O desconto já foi decidido.")).toBeInTheDocument();
    expect(body("POST")).toEqual({ approve: true });

    respond = () => jsonResponse(grant());
    await user.click(screen.getByRole("button", { name: "Recusar" }));
    const dialog = screen.getByRole("alertdialog");
    await user.type(within(dialog).getByLabelText("Motivo"), "Sem verba");
    await user.click(within(dialog).getByRole("button", { name: "Recusar" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(sent("POST").url).toContain("finance/discounts/g1/decision");
    expect(body("POST")).toEqual({ approve: false, reason: "Sem verba" });
  });

  it("encerra a partir de um mês", async () => {
    const user = userEvent.setup();
    respond = () => problem("Mês inválido.");
    render(
      <DiscountList
        showStudent
        items={[
          grant({ status: "approved", can_decide: false, can_revoke: true }),
          grant({ id: "g2", status: "rejected", can_decide: false, decision_reason: "Sem verba" }),
        ]}
      />,
    );
    expect(screen.queryByRole("link")).toBeNull();
    expect(screen.getByText("Recusado: Sem verba")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Encerrar" }));
    const dialog = screen.getByRole("alertdialog");
    fireEvent.change(within(dialog).getByLabelText("Primeiro mês sem o desconto"), {
      target: { value: "2027-05" },
    });
    await user.type(within(dialog).getByLabelText("Motivo"), "Mudou a renda");
    await user.click(within(dialog).getByRole("button", { name: "Encerrar" }));
    expect(await within(dialog).findByText("Mês inválido.")).toBeInTheDocument();
    expect(body("POST")).toEqual({ from_month: "2027-05-01", reason: "Mudou a renda" });
  });
});

describe("DiscountTypes", () => {
  it("cria e edita", async () => {
    const user = userEvent.setup();
    respond = () => problem("Já existe um tipo com este nome.");
    const { container } = render(<DiscountTypes items={types} />);
    expect(screen.getByText("Inativo")).toBeInTheDocument();
    await expectAccessible(container);
    await user.click(screen.getByRole("button", { name: "Novo tipo" }));
    await user.type(screen.getByLabelText("Nome"), "Convênio");
    await user.selectOptions(screen.getByLabelText("Categoria"), "agreement");
    await user.type(screen.getByLabelText("Percentual sugerido (%)"), "10");
    await user.click(screen.getByRole("button", { name: "Salvar" }));
    expect(await screen.findByText("Já existe um tipo com este nome.")).toBeInTheDocument();
    expect(body("POST")).toEqual({
      name: "Convênio",
      kind: "agreement",
      default_percent: "10",
      is_active: true,
    });
    await user.click(screen.getByRole("button", { name: "Voltar" }));

    respond = () => jsonResponse(types[1]);
    await user.click(screen.getByRole("button", { name: "Editar Irmãos" }));
    expect(screen.getByLabelText("Percentual sugerido (%)")).toHaveValue("7,50");
    await user.click(screen.getByRole("checkbox"));
    await user.click(screen.getByRole("button", { name: "Salvar" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(sent("PUT").url).toContain("finance/discount-types/t2");
    expect(body("PUT")).toMatchObject({ is_active: true, default_percent: "7.50" });
  });

  it("explica a lista vazia", () => {
    render(<DiscountTypes items={[]} />);
    expect(screen.getByText("Nenhum tipo de desconto")).toBeInTheDocument();
  });
});
