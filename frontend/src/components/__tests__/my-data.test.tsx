import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ChangeActions } from "@/components/people/change-review";
import { ContactsEditor } from "@/components/people/contacts";
import { AddressCard, IdentityCard } from "@/components/portal/my-data";
import { buildDashboard } from "@/lib/dashboard";
import {
  changedFields,
  fieldList,
  fieldValue,
  type ChangeDetail,
  type MyData,
} from "@/lib/my-data";

const refresh = vi.fn();
const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh, push }) }));

const DATA: MyData = {
  person_id: "p1",
  name: "Rita Souza",
  is_self: true,
  is_student: false,
  identity: {
    full_name: "Rita Souza",
    social_name: "",
    birth_date: "1985-01-01",
    cpf: "52998224725",
    rg_number: "",
    rg_issuer: "",
    rg_state: "",
    mother_name: "",
    father_name: "",
  },
  contacts: [],
  address: null,
  emergency_contacts: [],
  pending_change: null,
  last_decision: null,
};

const REQUEST = { id: "r1", status: "pending" } as ChangeDetail;

const reply = (status: number, body: unknown = {}) =>
  new Response(status === 204 ? null : JSON.stringify(body), {
    status,
    headers: { "Content-Type": status >= 400 ? "application/problem+json" : "application/json" },
  });
const problem = (code: string, detail: string, errors: unknown = {}) =>
  reply(422, { type: "about:blank", title: "Erro", status: 422, code, detail, errors });

let fetchMock: ReturnType<typeof vi.fn>;
beforeEach(() => {
  vi.clearAllMocks();
  fetchMock = vi.fn();
  vi.stubGlobal("fetch", fetchMock);
});
const call = (n = 0) => fetchMock.mock.calls[n] as [string, RequestInit];

describe("campos críticos", () => {
  it("envia só o que mudou e mostra os valores como se lê", () => {
    const form = new FormData();
    for (const [k, v] of Object.entries(DATA.identity)) form.set(k, v ?? "");
    form.set("full_name", " Rita Prado ");
    expect([...changedFields(DATA.identity, form).entries()]).toEqual([
      ["full_name", "Rita Prado"],
    ]);
    expect(fieldList(["full_name", "cpf", "rg_number"])).toBe("Nome civil, CPF e RG");
    expect(fieldValue("cpf", "52998224725")).toBe("529.982.247-25");
    expect(fieldValue("birth_date", "1985-01-01")).toBe("01/01/1985");
    expect(fieldValue("father_name", "")).toBe("Não informado");
  });

  it("pede a alteração com comprovante e recusa o envio sem mudança", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValue(reply(201, DATA));
    render(<IdentityCard data={DATA} />);
    await user.click(screen.getByRole("button", { name: "Pedir alteração" }));
    await user.click(screen.getByRole("button", { name: "Enviar para a Secretaria" }));
    expect(screen.getByText("Nada foi alterado")).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();

    const name = screen.getByLabelText("Nome civil");
    await user.clear(name);
    await user.type(name, "Rita Prado");
    await user.selectOptions(screen.getByLabelText(/Tipo do comprovante/), "birth_certificate");
    await user.upload(
      screen.getByLabelText(/Foto ou PDF/),
      new File(["x"], "certidao.pdf", { type: "application/pdf" }),
    );
    await user.click(screen.getByRole("button", { name: "Enviar para a Secretaria" }));
    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1));
    expect(call()[0]).toBe("/api/bff/people/portal/p1/changes");
    const body = call()[1].body as FormData;
    expect([...body.keys()].sort()).toEqual(["file", "full_name", "proof_kind"]);
    await waitFor(() => expect(refresh).toHaveBeenCalled());
  });

  it("mostra o erro no campo", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValue(
      problem("invalid_cpf", "CPF inválido.", { cpf: ["CPF inválido."] }),
    );
    render(<IdentityCard data={DATA} />);
    await user.click(screen.getByRole("button", { name: "Pedir alteração" }));
    await user.type(screen.getByLabelText(/^CPF/), "1");
    await user.click(screen.getByRole("button", { name: "Enviar para a Secretaria" }));
    expect(await screen.findByText("CPF inválido.")).toBeInTheDocument();
    expect(screen.getByLabelText(/^CPF/)).toHaveAttribute("aria-invalid", "true");
  });

  it("com pedido aguardando, só permite cancelar", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValue(reply(204));
    render(
      <IdentityCard
        data={{
          ...DATA,
          pending_change: {
            id: "c1",
            created_at: "2026-12-26T12:00:00Z",
            values: [{ field: "full_name", value: "Rita Prado" }],
            has_proof: true,
          },
        }}
      />,
    );
    expect(screen.queryByRole("button", { name: "Pedir alteração" })).not.toBeInTheDocument();
    expect(screen.getByText("Rita Prado")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Cancelar pedido" }));
    await waitFor(() => expect(call()[0]).toBe("/api/bff/people/portal/changes/c1/cancel"));
  });

  it("mostra o motivo da recusa", () => {
    render(
      <IdentityCard
        data={{
          ...DATA,
          last_decision: {
            status: "rejected",
            decided_at: "2026-12-26T12:00:00Z",
            fields_changed: ["rg_number"],
            rejection_reason: "Envie a foto do RG.",
          },
        }}
      />,
    );
    expect(screen.getByText("Motivo: Envie a foto do RG.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Pedir alteração" })).toBeInTheDocument();
  });
});

describe("endereço e contatos", () => {
  it("preenche pelo CEP e salva também para o aluno marcado", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValueOnce(
      reply(200, {
        postal_code: "01310100",
        street: "Avenida Paulista",
        district: "Bela Vista",
        city_name: "São Paulo",
        city_ibge_code: "3550308",
        state: "SP",
      }),
    );
    fetchMock.mockResolvedValueOnce(reply(200, DATA));
    render(
      <AddressCard data={DATA} others={[{ person_id: "p2", name: "Lia Souza", is_self: false }]} />,
    );
    await user.type(screen.getByLabelText("CEP"), "01310-100");
    await user.click(screen.getByRole("button", { name: "Buscar endereço pelo CEP" }));
    await waitFor(() =>
      expect(screen.getByLabelText("Rua ou avenida")).toHaveValue("Avenida Paulista"),
    );
    await user.type(screen.getByLabelText("Número"), "1000");
    await user.click(screen.getByLabelText("Lia Souza"));
    await user.click(screen.getByRole("button", { name: "Salvar endereço" }));
    expect(await screen.findByText("Endereço salvo.")).toBeInTheDocument();
    expect(JSON.parse(String(call(1)[1].body))).toMatchObject({
      number: "1000",
      city_ibge_code: "3550308",
      also_for: ["p2"],
    });
  });

  it("aponta o campo do endereço e avisa do CEP incompleto", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValue(
      problem("validation_error", "UF inválida.", { "addresses.0.state": ["UF inválida."] }),
    );
    render(<AddressCard data={DATA} others={[]} />);
    await user.click(screen.getByRole("button", { name: "Buscar endereço pelo CEP" }));
    expect(screen.getByText("Informe o CEP com 8 números.")).toBeInTheDocument();
    await user.type(screen.getByLabelText("UF"), "ZZ");
    await user.click(screen.getByRole("button", { name: "Salvar endereço" }));
    await waitFor(() =>
      expect(screen.getByLabelText("UF")).toHaveAttribute("aria-invalid", "true"),
    );
  });

  it("salva contatos pela rota do portal e diz qual linha está errada", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValue(
      problem("validation_error", "Telefone inválido.", {
        "contacts.0.value": ["Telefone inválido."],
      }),
    );
    render(
      <ContactsEditor
        person={{ id: "p1", contacts: [{ id: "0", kind: "mobile", value: "1", is_primary: true }] }}
        path="people/portal/p1/contacts"
        canEdit
      />,
    );
    await user.click(screen.getByRole("button", { name: "Salvar contatos" }));
    expect(await screen.findByText("Item 1: Telefone inválido.")).toBeInTheDocument();
    expect(call()[0]).toBe("/api/bff/people/portal/p1/contacts");
  });
});

describe("conferência da Secretaria", () => {
  it("aprova e volta para a fila", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValue(reply(200));
    render(<ChangeActions request={REQUEST} />);
    await user.click(screen.getByRole("button", { name: "Aprovar e atualizar" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/app/pessoas/alteracoes"));
    expect(call()[0]).toBe("/api/bff/people/change-requests/r1/approve");
  });

  it("explica o CPF que já é de outra pessoa", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValue(problem("person_cpf_exists", "Já existe uma pessoa com este CPF."));
    render(<ChangeActions request={REQUEST} />);
    await user.click(screen.getByRole("button", { name: "Aprovar e atualizar" }));
    expect(await screen.findByText("Outra pessoa já tem este CPF")).toBeInTheDocument();
    expect(push).not.toHaveBeenCalled();
  });

  it("recusa com o motivo", async () => {
    const user = userEvent.setup();
    fetchMock.mockResolvedValue(reply(200));
    render(<ChangeActions request={REQUEST} />);
    await user.click(screen.getByRole("button", { name: "Recusar" }));
    const dialog = screen.getByRole("alertdialog");
    await user.type(within(dialog).getByLabelText("Motivo"), "Envie a foto do RG.");
    await user.click(within(dialog).getByRole("button", { name: "Recusar alteração" }));
    await waitFor(() => expect(push).toHaveBeenCalled());
    expect(JSON.parse(String(call()[1].body))).toEqual({ reason: "Envie a foto do RG." });
  });

  it("aparece no painel de início", () => {
    const input = { today: "2026-12-26" } as Parameters<typeof buildDashboard>[0];
    const find = (pending: number) =>
      buildDashboard({
        ...input,
        personChanges: { pending, oldest_at: "2026-12-20T12:00:00Z" },
      }).actions.find((a) => a.key === "person-changes");
    expect(find(0)).toBeUndefined();
    expect(find(2)?.title).toBe("2 alterações cadastrais a conferir");
    expect(find(2)?.detail).toContain("20/12/2026");
  });
});
