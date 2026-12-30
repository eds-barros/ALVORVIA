import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { ContractPanel } from "@/components/enrollment/contract-panel";
import { DocumentsChecklist } from "@/components/enrollment/documents-checklist";
import { EnrollmentActions } from "@/components/enrollment/enrollment-actions";
import {
  ContractTemplateForm,
  RequirementsSettings,
} from "@/components/enrollment/enrollment-settings";
import type { components } from "@/lib/api/schema";
import { buildDashboard } from "@/lib/dashboard";
import { contractStatus, documentStatus } from "@/lib/enrollment";
import { axeViolations, formatViolations } from "@/test/axe";
import { jsonResponse } from "@/test/jwt";

type S = components["schemas"];

const calls: { url: string; method: string; body: unknown }[] = [];

function stubFetch(handler: () => Response = () => jsonResponse({})) {
  calls.length = 0;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      calls.push({ url, method: init?.method ?? "GET", body: init?.body });
      return handler();
    }),
  );
}

const problem = (detail: string) =>
  jsonResponse({ title: "Erro", status: 409, code: "x", detail, errors: {} }, 409);
const json = (index = 0) => JSON.parse(String(calls[index]?.body));

const DOCS: S["DocumentStatus"][] = [
  {
    requirement_id: "r1",
    kind: "rg",
    kind_label: "RG",
    holder: "student",
    person_id: "p1",
    person_name: "Lia Souza",
    status: "missing",
    reason: "",
  },
  {
    requirement_id: "r2",
    kind: "cpf",
    kind_label: "CPF",
    holder: "financial_guardian",
    person_id: "p2",
    person_name: "Rita Souza",
    status: "waived",
    reason: "Entrega em mãos",
  },
];

const contract = (extra: Partial<S["Contract"]> = {}): S["Contract"] => ({
  id: "c1",
  status: "sent",
  is_electronic: true,
  template_version: 1,
  created_at: "2026-12-23T10:00:00Z",
  sent_at: "2026-12-23T10:00:00Z",
  expires_at: "2027-01-07T10:00:00Z",
  signed_at: null,
  cancel_reason: "",
  ...extra,
});

const REQ: S["Requirements"] = {
  documents_required: true,
  contract_required: true,
  pending: [],
  documents: DOCS,
  contracts: [],
  has_template: true,
  electronic_available: true,
  signer: { person_id: "p1", name: "Rita Souza", email: "rita@example.com" },
  can_simulate: true,
};

const panel = (req: Partial<S["Requirements"]>, editable = true) =>
  render(
    <ContractPanel
      enrollmentId="e1"
      requirements={{ ...REQ, ...req }}
      editable={editable}
      canDownload
    />,
  );

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const school = { active_students: 0, active_class_groups: 0 };

describe("rótulos e painel de início", () => {
  it("traduz situações e avisa sobre contrato não enviado", () => {
    expect(documentStatus("expired")).toEqual({ label: "Vencido", tone: "danger" });
    expect(documentStatus("x").label).toBe("x");
    expect(contractStatus("failed").label).toBe("Falha no envio");
    expect(contractStatus("y").tone).toBe("neutral");
    const one = buildDashboard({
      today: "2026-12-23",
      pendingEnrollments: { ...school, pending: 1, contracts_failed: 1, failed_enrollment_id: "1" },
    });
    expect(one.actions[0]).toMatchObject({ key: "contracts-failed", href: "/app/matriculas/1" });
    const two = buildDashboard({
      today: "2026-12-23",
      pendingEnrollments: {
        ...school,
        pending: 2,
        contracts_failed: 2,
        failed_enrollment_id: null,
      },
    });
    expect(two.actions[0]?.href).toBe("/app/matriculas?status=pending");
  });

  it("bloqueia a efetivação com pendências", () => {
    render(<EnrollmentActions id="e1" studentName="Lia" blocked />);
    expect(screen.getByRole("button", { name: "Efetivar matrícula" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Cancelar matrícula" })).toBeEnabled();
  });
});

describe("DocumentsChecklist", () => {
  const props = { enrollmentId: "e1", documents: DOCS, required: true };

  it("dispensa com justificativa e desfaz", async () => {
    stubFetch();
    const user = userEvent.setup();
    const { container } = render(<DocumentsChecklist {...props} canWaive canOpenPerson />);
    expect(screen.getByRole("link", { name: /Abrir cadastro/ })).toHaveAttribute(
      "href",
      "/app/pessoas/p1",
    );
    expect(formatViolations(await axeViolations(container))).toBe("");
    await user.click(screen.getByRole("button", { name: "Dispensar RG" }));
    const confirm = screen.getByRole("button", { name: "Dispensar documento" });
    expect(confirm).toBeDisabled();
    await user.type(screen.getByLabelText("Justificativa"), "Segunda via pedida");
    await user.click(confirm);
    await waitFor(() => expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument());
    expect(calls[0]).toMatchObject({
      method: "POST",
      url: "/api/bff/enrollment/enrollments/e1/requirements/r1/waiver",
    });
    expect(json()).toEqual({ reason: "Segunda via pedida" });
    await user.click(screen.getByRole("button", { name: /Desfazer dispensa/ }));
    expect(calls[1]?.method).toBe("DELETE");
  });

  it("mostra erro no diálogo e esconde ações sem permissão", async () => {
    stubFetch(() => problem("Já dispensado."));
    const user = userEvent.setup();
    const { rerender } = render(<DocumentsChecklist {...props} canWaive canOpenPerson />);
    await user.click(screen.getByRole("button", { name: "Dispensar RG" }));
    await user.type(screen.getByLabelText("Justificativa"), "Motivo válido");
    await user.click(screen.getByRole("button", { name: "Dispensar documento" }));
    expect(await screen.findByText("Já dispensado.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Cancelar" }));
    rerender(
      <DocumentsChecklist {...props} required={false} canWaive={false} canOpenPerson={false} />,
    );
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
    expect(screen.getByText(/a lista é informativa/)).toBeInTheDocument();
    rerender(<DocumentsChecklist {...props} documents={[]} canWaive canOpenPerson />);
    expect(screen.getByText(/Nenhum documento é exigido/)).toBeInTheDocument();
  });
});

describe("ContractPanel", () => {
  it("gera o contrato eletrônico ou em papel", async () => {
    stubFetch();
    const user = userEvent.setup();
    panel({});
    await user.click(screen.getByRole("button", { name: /assinatura eletrônica/ }));
    await waitFor(() => expect(json()).toEqual({ electronic: true }));
    await user.click(screen.getByRole("button", { name: /assinar em papel/ }));
    await waitFor(() => expect(json(1)).toEqual({ electronic: false }));
  });

  it("mostra o e-mail de destino e só envia se houver um", () => {
    const { unmount } = panel({});
    expect(screen.getByText("rita@example.com")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Trocar e-mail" })).toHaveAttribute(
      "href",
      "/app/pessoas/p1?aba=contatos",
    );
    unmount();
    panel({ signer: { person_id: "p1", name: "Rita Souza", email: "" } });
    expect(screen.getByRole("link", { name: "Cadastrar e-mail" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /assinatura eletrônica/ })).toBeDisabled();
    expect(screen.getByRole("button", { name: /assinar em papel/ })).toBeEnabled();
  });

  it("orienta quando falta o provedor ou o modelo", () => {
    const { unmount } = panel({ electronic_available: false, contract_required: false });
    expect(screen.getByText(/ainda não está configurada/)).toBeInTheDocument();
    expect(screen.getByText(/não exige contrato assinado/)).toBeInTheDocument();
    unmount();
    panel({ has_template: false }).unmount();
    panel({}, false);
    expect(screen.getByText("Nenhum contrato gerado.")).toBeInTheDocument();
  });

  it("simula a assinatura, abre o PDF e cancela com motivo", async () => {
    stubFetch(() => jsonResponse({ url: "/api/v1/documents/files/t/" }));
    const open = vi.spyOn(window, "open").mockReturnValue(null);
    const user = userEvent.setup();
    const { container } = panel({ contracts: [contract()] });
    expect(formatViolations(await axeViolations(container))).toBe("");
    expect(screen.queryByRole("button", { name: /assinar em papel/ })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Simular assinatura" }));
    await waitFor(() => expect(json()).toEqual({ refuse: false }));
    await user.click(screen.getByRole("button", { name: "Abrir PDF" }));
    await waitFor(() =>
      expect(open).toHaveBeenCalledWith("/api/bff/documents/files/t/", "_blank", "noopener"),
    );
    await user.click(screen.getByRole("button", { name: "Cancelar contrato" }));
    await user.type(screen.getByLabelText("Motivo"), "Dados errados");
    await user.click(screen.getAllByRole("button", { name: "Cancelar contrato" }).at(-1)!);
    await waitFor(() => expect(json(2)).toEqual({ reason: "Dados errados" }));
  });

  it("anexa o contrato em papel e reenvia o que falhou", async () => {
    stubFetch(() => problem("Tipo de arquivo não permitido."));
    const user = userEvent.setup();
    const { unmount } = panel({ contracts: [contract({ is_electronic: false })] });
    const file = new File(["x"], "c.pdf", { type: "application/pdf" });
    fireEvent.change(screen.getByLabelText(/Anexar contrato assinado/), {
      target: { files: [file] },
    });
    expect(await screen.findByText("Tipo de arquivo não permitido.")).toBeInTheDocument();
    expect(calls[0]?.url).toBe("/api/bff/enrollment/contracts/c1/sign-on-paper");
    unmount();
    panel({
      contracts: [
        contract({ status: "failed" }),
        contract({ id: "c0", status: "cancelled", cancel_reason: "Erro" }),
        contract({ id: "c9", status: "signed", signed_at: "2026-12-23T11:00:00Z" }),
      ],
    });
    expect(screen.getByText("Motivo: Erro")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Reenviar" }));
    await waitFor(() => expect(calls.at(-1)?.url).toContain("/resend"));
  });
});

describe("configuração", () => {
  const settings: S["RequirementSettings"] = {
    kinds: [
      { value: "rg", label: "RG" },
      { value: "cpf", label: "CPF" },
    ],
    requirements: [
      {
        id: "q1",
        kind: "rg",
        kind_label: "RG",
        holder: "student",
        program_id: null,
        program_name: "",
      },
    ],
  };

  it("exige e deixa de exigir documento", async () => {
    stubFetch();
    const user = userEvent.setup();
    const { container } = render(
      <RequirementsSettings settings={settings} programs={[{ id: "g1", name: "Fundamental" }]} />,
    );
    expect(formatViolations(await axeViolations(container))).toBe("");
    await user.selectOptions(screen.getByLabelText("Documento"), "cpf");
    await user.selectOptions(screen.getByLabelText("De quem"), "financial_guardian");
    await user.click(screen.getByRole("button", { name: "Exigir documento" }));
    await waitFor(() =>
      expect(json()).toEqual({ kind: "cpf", holder: "financial_guardian", program_id: null }),
    );
    await user.click(screen.getByRole("button", { name: /Deixar de exigir RG/ }));
    await user.click(screen.getByRole("button", { name: "Deixar de exigir" }));
    await waitFor(() => expect(calls.at(-1)?.method).toBe("DELETE"));
  });

  it("mostra a lista vazia e o erro ao salvar", async () => {
    stubFetch(() => problem("Este documento já é exigido."));
    const user = userEvent.setup();
    render(<RequirementsSettings settings={{ ...settings, requirements: [] }} programs={[]} />);
    expect(screen.getByText(/Nenhum documento exigido/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Exigir documento" }));
    expect(await screen.findByText("Este documento já é exigido.")).toBeInTheDocument();
  });

  it("insere campo e publica o modelo", async () => {
    stubFetch();
    const user = userEvent.setup();
    const template: S["ContractTemplate"] = {
      version: 0,
      title: "",
      body: "",
      published_at: null,
      fields_available: [{ value: "aluno_nome", label: "Nome civil do aluno" }],
    };
    const { rerender, container } = render(<ContractTemplateForm template={template} />);
    expect(formatViolations(await axeViolations(container))).toBe("");
    const publish = screen.getByRole("button", { name: "Publicar nova versão" });
    expect(publish).toBeDisabled();
    await user.type(screen.getByLabelText("Título"), "Contrato");
    await user.click(screen.getByRole("button", { name: "Nome civil do aluno" }));
    await user.click(publish);
    const saved = { title: "Contrato", body: "{{aluno_nome}}" };
    await waitFor(() => expect(json()).toEqual(saved));
    rerender(
      <ContractTemplateForm
        template={{ ...template, ...saved, version: 1, published_at: "2026-12-23T10:00:00Z" }}
      />,
    );
    expect(await screen.findByText("Modelo publicado")).toBeInTheDocument();
    expect(screen.getByText(/Versão 1 em uso/)).toBeInTheDocument();
  });
});
