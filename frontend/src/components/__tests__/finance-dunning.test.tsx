import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { DunningSteps } from "@/components/finance/dunning-steps";
import { InstallmentTable } from "@/components/finance/installment-table";
import { PortalInstallments } from "@/components/finance/portal-finance";
import { ReminderButton } from "@/components/finance/reminder-button";
import { buildDashboard } from "@/lib/dashboard";
import {
  installmentTitle,
  noticeLabel,
  offsetLabel,
  type Debtor,
  type DunningStep,
  type Installment,
  type PortalInstallment,
} from "@/lib/finance";
import { axeViolations, formatViolations } from "@/test/axe";
import { jsonResponse } from "@/test/jwt";

const calls: { url: string; method: string; body: string }[] = [];
let respond: () => Response;
beforeEach(() => {
  calls.length = 0;
  respond = () => jsonResponse({});
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      calls.push({ url, method: init?.method ?? "GET", body: String(init?.body ?? "") });
      return respond();
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

const problem = (detail: string, errors = {}) =>
  jsonResponse({ type: "about:blank", title: "x", status: 422, code: "x", detail, errors }, 422);
const body = () => JSON.parse(calls.at(-1)!.body) as Record<string, unknown>;
async function expectAccessible(node: Element) {
  expect(formatViolations(await axeViolations(node))).toBe("");
}

const debtor = (over: Partial<Debtor> = {}): Debtor => ({
  payer_id: "p1",
  payer_name: "Rita Souza",
  students: ["Lia Souza"],
  installments: 2,
  amount: "1800.00",
  updated_amount: "1854.00",
  max_delay: 40,
  last_notice: null,
  can_remind: true,
  ...over,
});

const step = (over: Partial<DunningStep> = {}): DunningStep => ({
  id: "s1",
  offset_days: 5,
  subject: "Parcela em aberto",
  message: "Ainda não identificamos o pagamento.",
  is_active: true,
  ...over,
});

describe("rótulos", () => {
  it("descreve o dia da etapa, o resultado e o saldo importado", () => {
    expect(offsetLabel(-3)).toBe("3 dias antes do vencimento");
    expect(offsetLabel(0)).toBe("No dia do vencimento");
    expect(offsetLabel(1)).toBe("1 dia depois do vencimento");
    expect(noticeLabel("sent")).toBe("Enviado");
    expect(noticeLabel("muted")).toBe("Lembretes desativados");
    expect(noticeLabel("no_access")).toBe("Sem acesso ao portal");
    const plan = { sequence: 3, installments_count: 12, description: "" };
    expect(installmentTitle(plan)).toBe("Parcela 3 de 12");
    expect(installmentTitle({ ...plan, description: "Mensalidade 05/2026" })).toBe(
      "Mensalidade 05/2026",
    );
  });
});

describe("lembrete manual", () => {
  it("envia e mostra o resultado", async () => {
    respond = () => jsonResponse({ outcome: "sent" });
    const user = userEvent.setup();
    render(<ReminderButton debtor={debtor()} />);
    await user.click(screen.getByRole("button", { name: "Enviar lembrete para Rita Souza" }));
    await expectAccessible(screen.getByRole("alertdialog"));
    await user.click(screen.getByRole("button", { name: "Enviar" }));
    expect(calls[0]).toMatchObject({
      url: "/api/bff/finance/delinquency/p1/reminder",
      method: "POST",
    });
    expect(await screen.findByText("Lembrete enviado")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Concluir" }));
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
    expect(calls).toHaveLength(1);
  });

  it("avisa quando nada saiu e mostra a recusa da API", async () => {
    const user = userEvent.setup();
    render(<ReminderButton debtor={debtor()} />);
    const start = () =>
      user.click(screen.getByRole("button", { name: "Enviar lembrete para Rita Souza" }));
    respond = () => jsonResponse({ outcome: "no_access" });
    await start();
    await user.click(screen.getByRole("button", { name: "Enviar" }));
    expect(await screen.findByText(/não tem acesso ao portal/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Voltar" }));
    respond = () => problem("Fora do horário de contato definido nos Parâmetros.");
    await start();
    expect(screen.queryByText(/não tem acesso ao portal/)).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Enviar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Fora do horário");
  });

  it("fica desligado depois do lembrete do dia", () => {
    render(<ReminderButton debtor={debtor({ can_remind: false })} />);
    expect(screen.getByRole("button")).toBeDisabled();
  });
});

describe("régua de cobrança", () => {
  it("começa pela régua sugerida e mostra o erro", async () => {
    respond = () => problem("A régua já tem etapas.");
    const user = userEvent.setup();
    const { container } = render(<DunningSteps items={[]} />);
    await expectAccessible(container);
    await user.click(screen.getByRole("button", { name: "Usar a régua sugerida" }));
    expect(calls[0]?.url).toBe("/api/bff/finance/dunning/suggested");
    expect(await screen.findByRole("alert")).toHaveTextContent("A régua já tem etapas.");
  });

  it("cria uma etapa antes do vencimento", async () => {
    const user = userEvent.setup();
    const { container } = render(<DunningSteps items={[step()]} />);
    await expectAccessible(container);
    await user.click(screen.getByRole("button", { name: "Nova etapa" }));
    await user.selectOptions(screen.getByLabelText("Quando enviar"), "before");
    await user.clear(screen.getByLabelText("Dias"));
    await user.type(screen.getByLabelText("Dias"), "3");
    await user.type(screen.getByLabelText("Assunto"), "Vence em breve");
    await user.type(screen.getByLabelText("Mensagem"), "Confira abaixo:");
    await expectAccessible(screen.getByRole("dialog"));
    await user.click(screen.getByRole("button", { name: "Salvar" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(calls[0]).toMatchObject({ url: "/api/bff/finance/dunning/steps", method: "POST" });
    expect(body()).toEqual({
      offset_days: -3,
      subject: "Vence em breve",
      message: "Confira abaixo:",
      is_active: false,
    });
  });

  it("edita, com o erro no campo certo, e aceita o dia do vencimento", async () => {
    respond = () =>
      problem("Já existe uma etapa neste dia.", {
        offset_days: ["Já existe uma etapa neste dia."],
      });
    const user = userEvent.setup();
    render(<DunningSteps items={[step()]} />);
    await user.click(
      screen.getByRole("button", { name: "Editar a etapa 5 dias depois do vencimento" }),
    );
    await user.clear(screen.getByLabelText("Dias"));
    await user.click(screen.getByRole("button", { name: "Salvar" }));
    await waitFor(() =>
      expect(screen.getByLabelText("Dias")).toHaveAttribute("aria-invalid", "true"),
    );
    expect(body().offset_days).toBeNull();
    await user.selectOptions(screen.getByLabelText("Quando enviar"), "on");
    await user.click(screen.getByRole("button", { name: "Salvar" }));
    await waitFor(() => expect(calls).toHaveLength(2));
    expect(calls[1]).toMatchObject({ url: "/api/bff/finance/dunning/steps/s1", method: "PUT" });
    expect(body()).toMatchObject({ offset_days: 0, is_active: true });
    expect(await screen.findAllByRole("alert")).not.toHaveLength(0);
  });

  it("exclui com confirmação e esconde a criação no limite", async () => {
    const user = userEvent.setup();
    const items = Array.from({ length: 10 }, (_, i) =>
      step({ id: `s${i}`, offset_days: i, is_active: i > 0 }),
    );
    render(<DunningSteps items={items} />);
    expect(screen.queryByRole("button", { name: "Nova etapa" })).not.toBeInTheDocument();
    expect(screen.getByText("Desligada")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Excluir a etapa No dia do vencimento" }));
    respond = () => problem("Falhou.");
    await user.click(screen.getByRole("button", { name: "Excluir" }));
    expect(await screen.findByText("Falhou.")).toBeInTheDocument();
    respond = () => new Response(null, { status: 204 });
    await user.click(screen.getByRole("button", { name: "Excluir" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument());
    expect(calls.at(-1)).toMatchObject({
      url: "/api/bff/finance/dunning/steps/s0",
      method: "DELETE",
    });
  });
});

describe("saldo importado", () => {
  it("aparece pela descrição para a equipe, sem link de matrícula", () => {
    const item = {
      id: "i1",
      enrollment_id: null,
      student_name: "Lia Souza",
      sequence: 1,
      installments_count: 0,
      description: "Mensalidade 05/2026",
      competence: "2026-05-01",
      due_date: "2026-05-10",
      status: "open",
      is_overdue: true,
      can_receive: true,
      can_manage: true,
      charge: null,
    } as Installment;
    render(<InstallmentTable items={[item]} showStudent linkEnrollment />);
    expect(screen.getByText("Saldo importado")).toBeInTheDocument();
    expect(screen.queryByRole("link")).not.toBeInTheDocument();
    expect(
      screen.getByRole("button", {
        name: "Registrar pagamento da cobrança Mensalidade 05/2026 de Lia Souza",
      }),
    ).toBeInTheDocument();
  });

  it("aparece pela descrição no portal", () => {
    const item = {
      id: "i1",
      description: "Mensalidade 05/2026",
      competence: "2026-05-01",
      due_date: "2026-05-10",
      net_amount: "850.00",
      status: "open",
      is_overdue: true,
    } as PortalInstallment;
    render(<PortalInstallments items={[item]} />);
    expect(screen.getByText("Mensalidade 05/2026")).toBeInTheDocument();
  });
});

describe("painel de início", () => {
  const buckets = (old: number) => [1, old, 0, 0].map((installments) => ({ installments }));

  it("mostra o valor em atraso e chama atenção depois de 30 dias", () => {
    const { kpis, actions } = buildDashboard({
      today: "2026-12-21",
      delinquency: { amount: "1800.00", rate: "12.5", count: 2, buckets: buckets(3) },
    });
    expect(kpis[0]).toMatchObject({
      label: "Em atraso",
      hint: "2 responsáveis · 12,5% do que venceu em 12 meses",
    });
    expect(String(kpis[0]?.value)).toMatch(/1\.800,00/);
    expect(actions[0]?.title).toBe("3 parcelas vencidas há mais de 30 dias");
  });

  it("sem taxa nem atraso antigo, só o indicador", () => {
    const { kpis, actions } = buildDashboard({
      today: "2026-12-21",
      delinquency: { amount: "100.00", rate: null, count: 1, buckets: buckets(0) },
    });
    expect(kpis[0]?.hint).toBe("1 responsável");
    expect(actions).toEqual([]);
  });
});
