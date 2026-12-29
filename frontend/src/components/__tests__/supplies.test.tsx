import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { MovementTable } from "@/components/supplies/movements";
import { StockItems, StockLocations } from "@/components/supplies/registers";
import { RequestDialog, RequestList } from "@/components/supplies/requests";
import { MovementDialog, StockTable } from "@/components/supplies/stock";
import { accessContext, BACKOFFICE_NAV, TEACHER_NAV, visibleNavItems } from "@/lib/navigation";
import {
  formatChange,
  formatQuantity,
  stockStatus,
  type StockItem,
  type StockLevel,
  type StockLocation,
  type StockMovement,
  type SupplyRequest,
} from "@/lib/supplies";
import { axeViolations, formatViolations } from "@/test/axe";
import { jsonResponse } from "@/test/jwt";

const calls: { url: string; method: string; body: Record<string, unknown> }[] = [];
let respond: () => Response;
beforeEach(() => {
  calls.length = 0;
  respond = () => jsonResponse({}, 201);
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      const body = init?.body ? JSON.parse(String(init.body)) : {};
      calls.push({ url, method: init?.method ?? "GET", body });
      return respond();
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

const refuse =
  (detail: string, errors: Record<string, string[]> = {}) =>
  () =>
    jsonResponse({ type: "about:blank", title: "x", status: 422, code: "x", detail, errors }, 422);
async function expectAccessible(node: Element) {
  expect(formatViolations(await axeViolations(node))).toBe("");
}
const dialog = () => within(screen.getByRole("dialog"));
const closed = () => waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());

const paper: StockItem = {
  id: "i1",
  name: "Papel",
  category: "Papelaria",
  measure: "ream",
  is_active: true,
};
const bleach: StockItem = { ...paper, id: "i2", name: "Água sanitária", measure: "l" };
const place = (id: string, name: string, unit = "u1"): StockLocation => ({
  id,
  name,
  unit_id: unit,
  unit_name: unit === "u1" ? "Sede" : "Norte",
  is_active: true,
});
const places = [place("l1", "Almoxarifado"), place("l2", "Depósito")];
const level = (over: Partial<StockLevel> = {}): StockLevel => ({
  id: "n1",
  item: paper,
  location_id: "l1",
  location_name: "Almoxarifado",
  unit_name: "Sede",
  quantity: "8.000",
  minimum: "0.000",
  is_low: false,
  can_manage: true,
  ...over,
});
const request = (over: Partial<SupplyRequest> = {}): SupplyRequest => ({
  id: "r1",
  created_at: "2027-03-01T12:00:00Z",
  unit_id: "u1",
  unit_name: "Sede",
  purpose: "Provas",
  status: "pending",
  requested_by_name: "Ana Lima",
  decided_by_name: "",
  decided_at: null,
  reason: "",
  items: [
    {
      id: "x1",
      item_id: "i1",
      item_name: "Papel",
      measure: "ream",
      quantity: "3.000",
      delivered: "0.000",
    },
  ],
  can_decide: true,
  can_cancel: true,
  ...over,
});

describe("formatos", () => {
  it("escreve quantidades e situação", () => {
    expect(formatQuantity("1.000", "ream")).toBe("1 resma");
    expect(formatQuantity("1500.500", "l")).toBe("1.500,5 L");
    expect(formatQuantity("0.000", "box")).toBe("0 caixas");
    expect(formatChange("-2.000", "box")).toBe("−2 caixas");
    expect(formatChange("3.000", "unit")).toBe("+3 unidades");
    expect(stockStatus({ quantity: "0.000", is_low: true }).label).toBe("Sem saldo");
    expect(stockStatus({ quantity: "2.000", is_low: true }).label).toBe("Repor");
    expect(stockStatus({ quantity: "2.000", is_low: false }).label).toBe("Disponível");
  });
});

describe("estoque", () => {
  it("registra uma transferência e mostra a recusa do servidor", async () => {
    const user = userEvent.setup();
    render(<MovementDialog items={[paper, bleach]} locations={places} />);
    await user.click(screen.getByRole("button", { name: "Registrar movimento" }));
    expect(dialog().queryByRole("option", { name: "Contagem" })).toBeNull();
    await user.selectOptions(dialog().getByLabelText("Tipo"), "transfer");
    await user.selectOptions(dialog().getByLabelText("Item"), "i1");
    await user.selectOptions(dialog().getByLabelText("De"), "l1");
    const target = dialog().getByLabelText("Para");
    expect(within(target).queryByRole("option", { name: "Almoxarifado" })).toBeNull();
    await user.selectOptions(target, "l2");
    await user.type(dialog().getByLabelText("Quantidade (resmas)"), "2,5");
    await expectAccessible(screen.getByRole("dialog"));
    respond = refuse("Papel: use um número inteiro.", {
      quantity: ["Papel: use um número inteiro."],
    });
    await user.click(dialog().getByRole("button", { name: "Registrar" }));
    expect(await dialog().findByLabelText("Quantidade (resmas)")).toBeInvalid();
    expect(calls[0]!.body).toMatchObject({
      kind: "transfer",
      item_id: "i1",
      location_id: "l1",
      target_location_id: "l2",
      quantity: "2.5",
      expected_quantity: null,
    });
  });

  it("conta pela linha, com o saldo visto, e define o mínimo", async () => {
    const user = userEvent.setup();
    const { container } = render(
      <StockTable
        levels={[level(), level({ id: "n2", item: bleach, can_manage: false })]}
        items={[paper, bleach]}
        locations={places}
      />,
    );
    await expectAccessible(container);
    expect(screen.getAllByRole("button", { name: /^Movimentar/ })).toHaveLength(1);
    await user.click(screen.getByRole("button", { name: "Movimentar Papel, Almoxarifado" }));
    await user.selectOptions(dialog().getByLabelText("Tipo"), "count");
    await user.type(dialog().getByLabelText("Quantidade contada (resmas)"), "6");
    await user.type(dialog().getByLabelText("Motivo do ajuste"), "Inventário");
    await user.click(dialog().getByRole("button", { name: "Registrar" }));
    await closed();
    expect(calls[0]!.body).toMatchObject({
      kind: "count",
      item_id: "i1",
      location_id: "l1",
      quantity: "6",
      expected_quantity: "8.000",
      note: "Inventário",
    });
    await user.click(screen.getByRole("button", { name: "Estoque mínimo de Papel, Almoxarifado" }));
    const input = dialog().getByLabelText("Mínimo (resmas)");
    expect(input).toHaveValue("0");
    await user.clear(input);
    await user.type(input, "4");
    await user.click(dialog().getByRole("button", { name: "Salvar" }));
    await closed();
    expect(calls[1]).toMatchObject({ method: "PUT", body: { minimum: "4", location_id: "l1" } });
  });

  it("pede os cadastros antes do primeiro movimento", async () => {
    const user = userEvent.setup();
    render(<MovementDialog items={[]} locations={[]} />);
    await user.click(screen.getByRole("button", { name: "Registrar movimento" }));
    expect(dialog().getByText("Cadastre antes um item e um local")).toBeInTheDocument();
    expect(dialog().getByRole("button", { name: "Registrar" })).toBeDisabled();
  });

  it("lista os movimentos com sinal e detalhe", async () => {
    const row: StockMovement = {
      id: "m1",
      created_at: "2027-03-01T12:00:00Z",
      kind: "transfer",
      item_name: "Papel",
      measure: "ream",
      location_name: "Almoxarifado",
      other_location_name: "Depósito",
      unit_name: "Sede",
      quantity: "-3.000",
      balance: "5.000",
      unit_cost: null,
      document_number: "",
      note: "",
      recorded_by_name: "Rui",
    };
    const entry: StockMovement = {
      ...row,
      id: "m2",
      kind: "entry",
      quantity: "8.000",
      other_location_name: "",
      document_number: "NF 7",
      unit_cost: "25.90",
    };
    const { container } = render(<MovementTable items={[row, entry]} />);
    expect(screen.getByText("Para Depósito")).toBeInTheDocument();
    expect(screen.getByText("−3 resmas")).toBeInTheDocument();
    expect(screen.getByText(/Nota NF 7\. R\$\s25,90 cada/)).toBeInTheDocument();
    await expectAccessible(container);
  });
});

describe("cadastros", () => {
  it("cria item e local; quem só consulta não edita", async () => {
    const user = userEvent.setup();
    const { rerender, container } = render(<StockItems items={[paper]} canManage />);
    await user.click(screen.getByRole("button", { name: "Novo item" }));
    await user.type(dialog().getByLabelText("Nome"), "Giz");
    await user.selectOptions(dialog().getByLabelText("Unidade de medida"), "box");
    await user.click(dialog().getByRole("button", { name: "Salvar" }));
    await closed();
    expect(calls[0]!.body).toEqual({ name: "Giz", category: "", measure: "box", is_active: true });
    await user.click(screen.getByRole("button", { name: "Editar Papel" }));
    await user.click(dialog().getByLabelText("Ativo"));
    respond = refuse("O item ainda tem saldo.", { is_active: ["O item ainda tem saldo."] });
    await user.click(dialog().getByRole("button", { name: "Salvar" }));
    expect(await dialog().findAllByText("O item ainda tem saldo.")).toHaveLength(2);
    expect(calls[1]).toMatchObject({ method: "PUT", body: { is_active: false } });
    await user.click(dialog().getByRole("button", { name: "Voltar" }));
    rerender(<StockItems items={[paper]} canManage={false} />);
    expect(screen.queryByRole("button")).toBeNull();
    await expectAccessible(container);
    respond = () => jsonResponse({}, 201);
    rerender(<StockLocations items={places} units={[{ id: "u1", name: "Sede" }]} canManage />);
    await user.click(screen.getByRole("button", { name: "Novo local" }));
    expect(dialog().getByLabelText("Unidade")).toHaveValue("u1");
    await user.type(dialog().getByLabelText("Nome"), "Cozinha");
    await user.click(dialog().getByRole("button", { name: "Salvar" }));
    await closed();
    expect(calls[2]!.body).toEqual({ unit_id: "u1", name: "Cozinha", is_active: true });
  });
});

describe("requisições", () => {
  it("pede mais de um item sem repetir", async () => {
    const user = userEvent.setup();
    render(
      <RequestDialog options={{ units: [{ id: "u1", name: "Sede" }], items: [paper, bleach] }} />,
    );
    await user.click(screen.getByRole("button", { name: "Pedir material" }));
    await user.type(dialog().getByLabelText("Para que será usado"), "Provas");
    await user.selectOptions(dialog().getByLabelText("Item 1"), "i1");
    await user.type(dialog().getByLabelText("Quantidade do item 1"), "3");
    await user.click(dialog().getByRole("button", { name: "Outro item" }));
    const second = dialog().getByLabelText("Item 2");
    expect(within(second).queryByRole("option", { name: "Papel" })).toBeNull();
    await user.selectOptions(second, "i2");
    await user.type(dialog().getByLabelText("Quantidade do item 2"), "0,5");
    await expectAccessible(screen.getByRole("dialog"));
    await user.click(dialog().getByRole("button", { name: "Enviar pedido" }));
    await closed();
    expect(calls[0]!.body).toEqual({
      unit_id: "u1",
      purpose: "Provas",
      items: [
        { item_id: "i1", quantity: "3" },
        { item_id: "i2", quantity: "0.5" },
      ],
    });
  });

  it("entrega em parte, recusa e mostra o que foi entregue", async () => {
    const user = userEvent.setup();
    const { rerender, container } = render(
      <RequestList items={[request()]} locations={[places[0]!, place("l3", "Sala", "u2")]} />,
    );
    await expectAccessible(container);
    expect(screen.queryByRole("button", { name: /Desistir/ })).toBeNull();
    await user.click(screen.getByRole("button", { name: "Entregar: Provas, de Ana Lima" }));
    expect(dialog().getByLabelText("Sai de")).toHaveValue("l1");
    expect(dialog().queryByRole("option", { name: "Sala" })).toBeNull();
    const quantity = dialog().getByLabelText("Papel");
    expect(quantity).toHaveValue("3");
    await user.clear(quantity);
    await user.type(quantity, "2");
    await user.click(dialog().getByRole("button", { name: "Confirmar entrega" }));
    await closed();
    expect(calls[0]!.body).toEqual({ location_id: "l1", items: [{ id: "x1", quantity: "2" }] });
    await user.click(screen.getByRole("button", { name: "Recusar: Provas, de Ana Lima" }));
    await user.type(dialog().getByLabelText("Motivo"), "Em falta");
    await user.click(dialog().getByRole("button", { name: "Recusar" }));
    await closed();
    expect(calls[1]!.body).toEqual({ reason: "Em falta" });
    const item = { ...request().items[0]!, delivered: "2.000" };
    const done = { status: "delivered", decided_by_name: "Rui", can_decide: false } as const;
    rerender(<RequestList items={[request({ ...done, items: [item] })]} locations={places} />);
    expect(screen.getByText("2 resmas de 3 resmas")).toBeInTheDocument();
    expect(screen.getByText(/Entregue por Rui/)).toBeInTheDocument();
  });

  it("quem pediu desiste, e não decide", async () => {
    const user = userEvent.setup();
    render(<RequestList items={[request()]} />);
    expect(screen.queryByRole("button", { name: /Entregar/ })).toBeNull();
    await user.click(screen.getByRole("button", { name: "Desistir do pedido: Provas" }));
    await user.click(screen.getByRole("button", { name: "Desistir" }));
    await waitFor(() => expect(calls[0]?.url).toBe("/api/bff/supplies/my-requests/r1/cancel"));
  });
});

describe("menu", () => {
  it("depende do módulo contratado e da permissão", () => {
    const ids = (nav: typeof BACKOFFICE_NAV, permissions: string[], modules = ["supplies"]) =>
      visibleNavItems(nav, accessContext(permissions, modules)).map((x) => x.id);
    expect(ids(BACKOFFICE_NAV, ["supplies.stock.view"])).toEqual(
      expect.arrayContaining(["stock", "supply-requests"]),
    );
    expect(ids(BACKOFFICE_NAV, ["supplies.stock.view"], [])).not.toContain("stock");
    expect(ids(TEACHER_NAV, ["supplies.request.create"])).toContain("supplies");
  });
});
