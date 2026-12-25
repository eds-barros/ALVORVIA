import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ChargeAttentionList } from "@/components/finance/charge-actions";
import { GatewayForm } from "@/components/finance/gateway-form";
import { InstallmentTable } from "@/components/finance/installment-table";
import { PortalInstallmentPanel, PortalInstallments } from "@/components/finance/portal-finance";
import { buildDashboard } from "@/lib/dashboard";
import {
  chargeError,
  chargeLabel,
  type ChargeAttention,
  type Gateway,
  type Installment,
  type InstallmentCharge,
  type PortalInstallmentDetail,
} from "@/lib/finance";
import { axeViolations, formatViolations } from "@/test/axe";
import { jsonResponse } from "@/test/jwt";
import { routerMock } from "@/test/mocks/next-navigation";

const calls: { url: string; method: string; body: string }[] = [];
let respond: (method: string, url: string) => Response;
beforeEach(() => {
  calls.length = 0;
  respond = () => jsonResponse({});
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
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const problem = (detail: string, status = 409, errors?: Record<string, string[]>) =>
  jsonResponse({ type: "about:blank", title: "x", status, code: "x", detail, errors }, status);
async function expectAccessible(node: Element) {
  const violations = await axeViolations(node);
  expect(violations, formatViolations(violations)).toEqual([]);
}

const charge = (over: Partial<InstallmentCharge> = {}): InstallmentCharge => ({
  id: "c1",
  status: "issued",
  error: "",
  is_day_only: false,
  can_simulate: false,
  ...over,
});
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
  competence: "2099-03-01",
  due_date: "2099-03-10",
  original_amount: "1000.00",
  amount: "1000.00",
  discount_amount: "0.00",
  net_amount: "1000.00",
  due_today: "1000.00",
  paid_on: null,
  paid_amount: null,
  needs_review: false,
  status: "open",
  is_overdue: false,
  cancel_label: "",
  cancel_reason: "",
  can_manage: false,
  can_receive: false,
  can_reverse: false,
  charge: null,
  can_charge: true,
  ...over,
});

describe("cobrança na lista de parcelas", () => {
  it("emite boleto e PIX", async () => {
    const user = userEvent.setup();
    render(<InstallmentTable items={[installment()]} />);
    await user.click(screen.getByRole("button", { name: /^Emitir boleto e PIX da parcela 3/ }));
    const dialog = screen.getByRole("alertdialog");
    expect(dialog).toHaveTextContent("ganha boleto com PIX");
    await expectAccessible(dialog);
    await user.click(within(dialog).getByRole("button", { name: "Emitir" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(calls[0]).toMatchObject({ method: "POST" });
    expect(calls[0]!.url).toContain("finance/installments/i1/charge");
  });

  it("avisa que o PIX da vencida vale só hoje e mostra o erro", async () => {
    const user = userEvent.setup();
    respond = () => problem("A escola ainda não configurou o gateway de pagamento.");
    render(
      <InstallmentTable items={[installment({ due_date: "2020-01-10", is_overdue: true })]} />,
    );
    await user.click(screen.getByRole("button", { name: /^Emitir boleto e PIX/ }));
    expect(screen.getByRole("alertdialog")).toHaveTextContent("vale só hoje");
    await user.click(screen.getByRole("button", { name: "Emitir" }));
    expect(await screen.findByText(/não configurou o gateway/)).toBeInTheDocument();
  });

  it("simula o pagamento na demonstração", async () => {
    const user = userEvent.setup();
    render(
      <InstallmentTable
        items={[installment({ can_charge: false, charge: charge({ can_simulate: true }) })]}
      />,
    );
    expect(screen.getByText("Boleto e PIX emitidos")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /^Simular pagamento/ }));
    await user.click(screen.getByRole("button", { name: "Simular" }));
    await waitFor(() => expect(calls[0]!.url).toContain("finance/charges/c1/simulate"));
  });

  it("descreve cada situação", () => {
    expect(chargeLabel(null)).toBe("");
    expect(chargeLabel(charge({ is_day_only: true }))).toBe("PIX do dia emitido");
    expect(chargeLabel(charge({ status: "queued" }))).toContain("em emissão");
    expect(chargeLabel(charge({ status: "failed" }))).toContain("Falha");
    expect(chargeLabel(charge({ status: "review" }))).toBe("Pagamento a conferir");
    expect(chargeLabel(charge({ status: "paid" }))).toBe("");
    expect(chargeError("payer_without_cpf")).toContain("CPF");
    expect(chargeError("outro")).toContain("Não foi possível");
  });
});

const attention = (over: Partial<ChargeAttention> = {}): ChargeAttention => ({
  id: "c1",
  status: "review",
  review_reason: "amount",
  error: "",
  enrollment_id: "e1",
  installment_id: "i1",
  student_name: "Lia Souza",
  payer_name: "Rita Souza",
  unit_name: "Sede",
  sequence: 3,
  description: "",
  due_date: "2099-03-10",
  installment_status: "open",
  received_on: "2027-03-10",
  received_amount: "1100.00",
  expected_amount: "1000.00",
  can_accept: true,
  ...over,
});

describe("cobranças a resolver", () => {
  it("dá baixa com o valor recebido, com motivo", async () => {
    const user = userEvent.setup();
    const { container } = render(<ChargeAttentionList items={[attention()]} />);
    await expectAccessible(container);
    await user.click(screen.getByRole("button", { name: "Dar baixa na parcela 3 de Lia Souza" }));
    const dialog = screen.getByRole("alertdialog");
    expect(dialog).toHaveTextContent("revisar a devolução");
    const confirm = within(dialog).getByRole("button", { name: "Dar baixa" });
    expect(confirm).toBeDisabled();
    await user.type(within(dialog).getByLabelText("Motivo"), "Conferido");
    await user.click(confirm);
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(JSON.parse(calls[0]!.body)).toEqual({ accept: true, reason: "Conferido" });
  });

  it("encerra sem baixa e mostra o erro da API", async () => {
    const user = userEvent.setup();
    respond = () => problem("Esta cobrança não está em conferência.");
    render(
      <ChargeAttentionList items={[attention({ can_accept: false, review_reason: "not_open" })]} />,
    );
    expect(screen.queryByRole("button", { name: /Dar baixa/ })).toBeNull();
    await user.click(screen.getByRole("button", { name: /^Encerrar sem baixa/ }));
    expect(screen.getByRole("alertdialog")).toHaveTextContent("não devolve dinheiro");
    await user.type(screen.getByLabelText("Motivo"), "Devolvido");
    await user.click(screen.getByRole("button", { name: "Encerrar" }));
    expect(await screen.findByText(/não está em conferência/)).toBeInTheDocument();
    expect(JSON.parse(calls[0]!.body)).toMatchObject({ accept: false });
    await user.click(screen.getByRole("button", { name: "Voltar" }));
    expect(screen.queryByRole("alertdialog")).toBeNull();
  });

  it("estorna o devolvido e explica a multa que faltou", async () => {
    const user = userEvent.setup();
    render(
      <ChargeAttentionList
        items={[
          attention({
            review_reason: "refunded",
            expected_amount: null,
            installment_status: "paid",
          }),
          attention({
            id: "c2",
            sequence: 4,
            received_amount: "1000.00",
            expected_amount: "1020.00",
          }),
        ]}
      />,
    );
    await user.click(screen.getByRole("button", { name: /^Estornar na parcela 3/ }));
    expect(screen.getByRole("alertdialog")).toHaveTextContent("volta a ficar em aberto");
    await user.click(screen.getByRole("button", { name: "Voltar" }));
    await user.click(screen.getByRole("button", { name: /^Dar baixa na parcela 4/ }));
    expect(screen.getByRole("alertdialog")).toHaveTextContent("é dispensada");
  });

  it("emite de novo a que falhou", async () => {
    const user = userEvent.setup();
    respond = () => problem("Há um pagamento desta parcela a conferir.");
    render(
      <ChargeAttentionList
        items={[
          attention({
            status: "failed",
            review_reason: "",
            error: "payer_without_cpf",
            received_on: null,
            received_amount: null,
            expected_amount: null,
          }),
        ]}
      />,
    );
    expect(screen.getByText(/Falta o CPF/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /^Emitir de novo/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("a conferir");
  });

  it("aparece nas pendências do início", () => {
    const { actions } = buildDashboard({
      today: "2027-03-01",
      charges: [{ status: "review" }, { status: "failed" }, { status: "failed" }],
    });
    expect(actions.map((a) => a.title)).toEqual([
      "1 pagamento a conferir",
      "2 cobranças não foram emitidas",
    ]);
  });
});

const gateway = (over: Partial<Gateway> = {}): Gateway => ({
  provider: "",
  is_sandbox: true,
  webhook_path: "",
  webhook_secret: "",
  providers: ["asaas", "fake"],
  production_allowed: false,
  ...over,
});

describe("gateway da escola", () => {
  it("salva a chave, limpa o campo e mostra o token uma vez", async () => {
    const user = userEvent.setup();
    respond = () =>
      jsonResponse(
        gateway({
          provider: "asaas",
          webhook_path: "/api/v1/webhooks/x/",
          webhook_secret: "token-novo",
        }),
      );
    const { container } = render(<GatewayForm gateway={gateway()} origin="https://escola.test" />);
    expect(screen.getByText(/Nenhum gateway configurado/)).toBeInTheDocument();
    expect(screen.queryByRole("option", { name: "Produção" })).toBeNull();
    const key = screen.getByLabelText("Chave de API");
    expect(key).toHaveAttribute("type", "password");
    await user.type(key, "chave");
    await user.click(screen.getByRole("button", { name: "Salvar" }));
    expect(await screen.findByText("token-novo")).toBeInTheDocument();
    expect(key).toHaveValue("");
    expect(JSON.parse(calls[0]!.body)).toEqual({
      provider: "asaas",
      is_sandbox: true,
      api_key: "chave",
    });
    expect(screen.getByText("https://escola.test/api/v1/webhooks/x/")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Copiar token" }));
    expect(await screen.findByText("Token copiado.")).toBeInTheDocument();
    await expectAccessible(container);
  });

  it("mostra os erros dos campos", async () => {
    const user = userEvent.setup();
    respond = () =>
      problem("Informe a chave de API.", 422, { api_key: ["A chave é obrigatória."] });
    render(<GatewayForm gateway={gateway({ production_allowed: true })} origin="https://x" />);
    await user.selectOptions(screen.getByLabelText("Ambiente"), "production");
    await user.click(screen.getByRole("button", { name: "Salvar" }));
    expect(await screen.findByText("A chave é obrigatória.")).toBeInTheDocument();
    expect(JSON.parse(calls[0]!.body)).toMatchObject({ is_sandbox: false });
    await user.selectOptions(screen.getByLabelText("Provedor"), "fake");
    expect(screen.queryByLabelText("Chave de API")).toBeNull();
  });
});

const portalItem = (over: Partial<PortalInstallmentDetail> = {}): PortalInstallmentDetail => ({
  id: "i1",
  student_id: "s1",
  period_name: "2027",
  sequence: 3,
  installments_count: 12,
  description: "",
  competence: "2027-03-01",
  due_date: "2027-03-10",
  net_amount: "1000.00",
  punctuality_amount: "50.00",
  charges_amount: "0.00",
  due_today: "950.00",
  late_fee_pct: "2.00",
  late_interest_pct: "1.00",
  status: "open",
  is_overdue: false,
  paid_on: null,
  paid_amount: null,
  charge_state: "ready",
  charge_error: "",
  pix_payload: "000201PIX",
  pix_qr: "data:image/svg+xml;base64,PHN2Zy8+",
  digitable_line: "00190.00009",
  bank_slip_url: "https://example.com/boleto.pdf",
  is_day_only: false,
  ...over,
});

describe("Financeiro no portal", () => {
  it("separa as parcelas por situação", async () => {
    const user = userEvent.setup();
    const { container } = render(
      <PortalInstallments
        items={[
          portalItem(),
          portalItem({
            id: "i2",
            competence: "2027-02-01",
            status: "paid",
            paid_on: "2027-02-08",
            paid_amount: "940.00",
          }),
        ]}
      />,
    );
    expect(screen.getByRole("link")).toHaveAttribute("href", "/portal/financeiro/i1");
    expect(screen.getByRole("link")).toHaveTextContent("950,00");
    await expectAccessible(container);
    await user.click(screen.getByRole("tab", { name: "Pagas" }));
    expect(screen.getByRole("link")).toHaveTextContent("940,00");
    await user.click(screen.getByRole("tab", { name: "Todas" }));
    expect(screen.getAllByRole("link")).toHaveLength(2);
  });

  it("diz quando não há parcelas em aberto", () => {
    render(<PortalInstallments items={[portalItem({ status: "waived" })]} />);
    expect(screen.getByText("Nenhuma parcela em aberto.")).toBeInTheDocument();
  });

  it("mostra PIX e boleto e copia o código", async () => {
    const user = userEvent.setup();
    const { container } = render(<PortalInstallmentPanel item={portalItem()} />);
    expect(screen.getByText("Desconto até o vencimento")).toBeInTheDocument();
    expect(screen.getByText(/multa de 2% e juros de 1%/)).toBeInTheDocument();
    expect(screen.getByRole("img", { name: /QR Code/ })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /Abrir boleto/ })).toHaveAttribute(
      "rel",
      "noopener noreferrer",
    );
    await user.click(screen.getByRole("button", { name: "Copiar código PIX" }));
    expect(await screen.findByText(/Cole no app do seu banco/)).toBeInTheDocument();
    expect(await navigator.clipboard.readText()).toBe("000201PIX");
    vi.spyOn(navigator.clipboard, "writeText").mockRejectedValue(new Error("negado"));
    await user.click(screen.getByRole("button", { name: "Copiar linha" }));
    expect(await screen.findByText(/Selecione o texto/)).toBeInTheDocument();
    await expectAccessible(container);
  });

  it("gera o PIX do dia para a parcela vencida", async () => {
    const user = userEvent.setup();
    const late = { is_overdue: true, punctuality_amount: "0.00", charges_amount: "23.33" };
    const { rerender } = render(
      <PortalInstallmentPanel item={portalItem({ ...late, charge_state: "available" })} />,
    );
    expect(screen.getByText("Multa e juros até hoje")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Gerar PIX" }));
    await waitFor(() => expect(calls[0]!.url).toContain("finance/portal/installments/i1/charge"));
    rerender(
      <PortalInstallmentPanel
        item={portalItem({ ...late, is_day_only: true, digitable_line: "" })}
      />,
    );
    expect(screen.getByText("Este PIX vale só hoje")).toBeInTheDocument();
    expect(screen.queryByText("Boleto")).toBeNull();
  });

  it("explica as situações sem pagamento", () => {
    const { rerender } = render(
      <PortalInstallmentPanel item={portalItem({ charge_state: "review" })} />,
    );
    expect(screen.getByText(/Não pague de novo/)).toBeInTheDocument();
    rerender(<PortalInstallmentPanel item={portalItem({ charge_state: "unavailable" })} />);
    expect(screen.getByText("Pagamento online indisponível")).toBeInTheDocument();
    rerender(
      <PortalInstallmentPanel
        item={portalItem({ charge_state: "failed", charge_error: "payer_without_cpf" })}
      />,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("Falta o seu CPF");
    rerender(<PortalInstallmentPanel item={portalItem({ charge_state: "failed" })} />);
    expect(screen.getByRole("alert")).toHaveTextContent("Tente de novo");
    rerender(
      <PortalInstallmentPanel
        item={portalItem({
          charge_state: "none",
          status: "paid",
          paid_on: "2027-03-08",
          paid_amount: "950.00",
        })}
      />,
    );
    expect(screen.getByText(/paga em 08\/03\/2027/)).toBeInTheDocument();
  });

  it("consulta até a cobrança ficar pronta e desiste depois de um tempo", async () => {
    vi.useFakeTimers();
    const refresh = vi.spyOn(routerMock, "refresh");
    render(<PortalInstallmentPanel item={portalItem({ charge_state: "queued" })} />);
    expect(screen.getByText(/alguns segundos/)).toBeInTheDocument();
    for (let i = 0; i < 25; i += 1) await act(() => vi.advanceTimersByTimeAsync(3000));
    expect(refresh).toHaveBeenCalledTimes(20);
    expect(screen.getByText(/demorando mais/)).toBeInTheDocument();
  });
});
