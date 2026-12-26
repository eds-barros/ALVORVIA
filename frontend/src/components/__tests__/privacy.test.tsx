import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { AnonymizePerson } from "@/components/people/person-extras";
import { FileButtons } from "@/components/privacy/file-buttons";
import { NewRequest } from "@/components/privacy/new-request";
import {
  PortalConsents,
  PortalRequestForm,
  PortalRequests,
} from "@/components/privacy/portal-privacy";
import { ErasureReview, RequestActions } from "@/components/privacy/request-actions";
import { PublishTerm, RetireTerm, RevokeConsent } from "@/components/privacy/terms";
import { buildDashboard } from "@/lib/dashboard";
import {
  blockerLabel,
  type ConsentTerm,
  type PortalConsent,
  type PortalPrivacy,
  type PortalRequest,
  type RequestDetail,
} from "@/lib/privacy";
import { axeViolations, formatViolations } from "@/test/axe";
import { jsonResponse } from "@/test/jwt";

const push = vi.fn();
const refresh = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push, refresh }) }));

const calls: { url: string; method: string; body: string }[] = [];
let respond: () => Response;
beforeEach(() => {
  calls.length = 0;
  push.mockClear();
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

const problem = (code: string, detail: string, errors = {}) =>
  jsonResponse({ type: "about:blank", title: "x", status: 409, code, detail, errors }, 409);
const body = () => JSON.parse(calls.at(-1)!.body) as Record<string, unknown>;
async function expectAccessible(node: Element) {
  expect(formatViolations(await axeViolations(node))).toBe("");
}

const request = (over: Partial<RequestDetail> = {}): RequestDetail => ({
  id: "r1",
  protocol: "LGPD-ABCD2345",
  kind: "access",
  status: "open",
  channel: "portal",
  subject_name: "Lia Souza",
  created_at: "2026-12-20T12:00:00Z",
  due_date: "2027-01-04",
  is_overdue: false,
  closed_at: null,
  subject_person_id: "p1",
  subject_exists: true,
  requester_name: "Rita Souza",
  requester_is_entitled: true,
  details: "",
  resolution: "",
  has_report: false,
  result_expires_at: null,
  erased_at: null,
  erasure: null,
  review_notes: [],
  blockers: [],
  retentions: [],
  events: [],
  ...over,
});

const portalRequest = (over: Partial<PortalRequest> = {}): PortalRequest => ({
  id: "r1",
  protocol: "LGPD-ABCD2345",
  kind: "access",
  status: "answered",
  subject_name: "Lia Souza",
  created_at: "2026-12-20T12:00:00Z",
  due_date: "2027-01-04",
  closed_at: "2026-12-22T12:00:00Z",
  resolution: "Segue o relatório.",
  can_download: true,
  result_expires_at: "2027-01-06T12:00:00Z",
  ...over,
});

const portal: PortalPrivacy = {
  subjects: [
    { person_id: "p2", name: "Rita Souza", is_self: true },
    { person_id: "p1", name: "Lia Souza", is_self: false },
  ],
  request_days: 15,
  requests: [],
  consents: [],
};

const consent = (over: Partial<PortalConsent> = {}): PortalConsent => ({
  term_id: "t1",
  purpose: "Uso de imagem",
  version: 2,
  body: "Autorizo o uso da imagem.",
  is_active: true,
  person_id: "p1",
  subject_name: "Lia Souza",
  consent_id: null,
  granted_at: null,
  ...over,
});

const term = (over: Partial<ConsentTerm> = {}): ConsentTerm => ({
  id: "t1",
  purpose: "Uso de imagem",
  version: 1,
  body: "Autorizo o uso da imagem.",
  published_at: "2026-12-01T12:00:00Z",
  is_active: true,
  active_consents: 0,
  revoked_consents: 0,
  ...over,
});

describe("atendimento", () => {
  it("exige o relatório antes da resposta", async () => {
    const { container, rerender } = render(<RequestActions request={request()} />);
    expect(screen.getByRole("button", { name: "Responder" })).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Gerar relatório" }));
    expect(calls.at(-1)).toMatchObject({
      url: "/api/bff/privacy/requests/r1/report",
      method: "POST",
    });
    await expectAccessible(container);

    rerender(<RequestActions request={request({ status: "in_progress", has_report: true })} />);
    expect(screen.getByRole("button", { name: "Gerar de novo" })).toBeEnabled();
    await userEvent.click(screen.getByRole("button", { name: "Responder" }));
    const dialog = screen.getByRole("alertdialog");
    expect(within(dialog).getByRole("button", { name: "Enviar resposta" })).toBeDisabled();
    await userEvent.type(within(dialog).getByLabelText("Resposta"), "Segue o relatório.");
    await userEvent.click(within(dialog).getByRole("button", { name: "Enviar resposta" }));
    expect(calls.at(-1)!.url).toBe("/api/bff/privacy/requests/r1/answer");
    expect(body()).toEqual({ resolution: "Segue o relatório." });
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
  });

  it("bloqueia a eliminação com impedimento e diz o que fazer", () => {
    const blocked = request({ kind: "erasure", blockers: ["open_installments"] });
    render(
      <>
        <RequestActions request={blocked} />
        <ErasureReview request={blocked} />
      </>,
    );
    expect(screen.getByRole("button", { name: "Eliminar os dados" })).toBeDisabled();
    expect(screen.getByText("Tem parcela em aberto. Receba ou cancele antes.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Recusar" })).toBeEnabled();
    expect(screen.getByText(/Só o protocolo/)).toBeInTheDocument();
    expect(blockerLabel("desconhecido")).toBe("desconhecido");
  });

  it("elimina com a decisão e mostra o erro no próprio diálogo", async () => {
    render(<RequestActions request={request({ kind: "erasure" })} />);
    respond = () => problem("person_has_active_links", "x", { blockers: ["active_student"] });
    await userEvent.click(screen.getByRole("button", { name: "Eliminar os dados" }));
    const dialog = screen.getByRole("alertdialog");
    expect(dialog).toHaveTextContent("Não é possível desfazer");
    await userEvent.type(within(dialog).getByLabelText("Decisão"), "Pedido legítimo.");
    await userEvent.click(within(dialog).getByRole("button", { name: "Eliminar definitivamente" }));
    expect(body()).toEqual({ reason: "Pedido legítimo." });
    expect(await within(dialog).findByRole("alert")).toHaveTextContent("Surgiu um impedimento");
  });

  it("depois da eliminação só resta responder", () => {
    const done = request({
      kind: "erasure",
      status: "in_progress",
      erased_at: "2026-12-22T12:00:00Z",
      subject_exists: false,
      erasure: { removed: ["Foto"], kept: [] },
    });
    render(
      <>
        <RequestActions request={done} />
        <ErasureReview request={done} />
      </>,
    );
    expect(screen.queryByRole("button", { name: "Recusar" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Eliminar os dados" })).toBeNull();
    expect(screen.getByRole("button", { name: "Responder" })).toBeEnabled();
    expect(screen.getByText("Foto")).toBeInTheDocument();
    expect(screen.getByText("Nada.")).toBeInTheDocument();
  });

  it("não gera relatório para quem perdeu o vínculo", async () => {
    render(<RequestActions request={request({ requester_is_entitled: false })} />);
    expect(screen.getByRole("button", { name: "Gerar relatório" })).toBeDisabled();
    respond = () => problem("privacy_request_closed", "Este pedido já foi encerrado.");
    await userEvent.click(screen.getByRole("button", { name: "Iniciar atendimento" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Este pedido já foi encerrado.");
  });
});

describe("registro pela escola", () => {
  it("busca a pessoa, registra e abre o pedido", async () => {
    render(<NewRequest />);
    await userEvent.click(screen.getByRole("button", { name: "Registrar pedido" }));
    const dialog = screen.getByRole("dialog");
    await userEvent.click(within(dialog).getByRole("button", { name: "Registrar" }));
    expect(calls).toHaveLength(0);
    expect(within(dialog).getAllByText("Busque e escolha a pessoa.").length).toBeGreaterThan(0);

    respond = () =>
      jsonResponse([{ id: "p1", display_name: "Lia Souza", birth_date: "2015-03-02" }]);
    await userEvent.type(within(dialog).getByLabelText("De quem são os dados"), "Lia{Enter}");
    expect(calls.at(-1)!.url).toBe("/api/bff/people?q=Lia");
    await userEvent.click(await within(dialog).findByRole("button", { name: /02\/03\/2015/ }));
    await userEvent.selectOptions(within(dialog).getByLabelText("Tipo de pedido"), "erasure");
    await userEvent.type(within(dialog).getByLabelText("Quem pediu e o que pediu"), "Mãe, balcão");
    await expectAccessible(dialog);
    respond = () => jsonResponse(request({ id: "novo" }), 201);
    await userEvent.click(within(dialog).getByRole("button", { name: "Registrar" }));
    expect(body()).toEqual({ person_id: "p1", kind: "erasure", details: "Mãe, balcão" });
    await waitFor(() => expect(push).toHaveBeenCalledWith("/app/privacidade/novo"));
  });

  it("avisa quando a busca não encontra ninguém", async () => {
    render(<NewRequest />);
    await userEvent.click(screen.getByRole("button", { name: "Registrar pedido" }));
    respond = () => jsonResponse([]);
    await userEvent.type(screen.getByLabelText("De quem são os dados"), "Zé");
    await userEvent.click(screen.getByRole("button", { name: "Buscar" }));
    expect(await screen.findByText("Ninguém encontrado com esse nome ou CPF.")).toBeInTheDocument();
  });
});

describe("termos", () => {
  it("publica termo novo e nova versão, e tira de uso", async () => {
    const { rerender } = render(<PublishTerm />);
    await userEvent.click(screen.getByRole("button", { name: "Novo termo" }));
    await userEvent.type(screen.getByLabelText("Finalidade"), "Uso de imagem");
    await userEvent.type(screen.getByLabelText("Texto do termo"), "Autorizo.");
    await userEvent.click(screen.getByRole("button", { name: "Publicar" }));
    expect(body()).toEqual({ purpose: "Uso de imagem", body: "Autorizo." });

    rerender(<PublishTerm term={term()} />);
    await userEvent.click(await screen.findByRole("button", { name: "Publicar nova versão" }));
    expect(screen.queryByLabelText("Finalidade")).toBeNull();
    fireEvent.change(screen.getByLabelText("Texto do termo"), { target: { value: "Texto novo" } });
    await userEvent.click(screen.getByRole("button", { name: "Publicar" }));
    expect(body()).toEqual({ purpose: "Uso de imagem", body: "Texto novo" });

    rerender(<RetireTerm term={term()} />);
    await userEvent.click(await screen.findByRole("button", { name: "Deixar de oferecer" }));
    const dialog = screen.getByRole("alertdialog");
    await userEvent.click(within(dialog).getByRole("button", { name: "Deixar de oferecer" }));
    expect(calls.at(-1)!.url).toBe("/api/bff/privacy/terms/t1/retire");
  });

  it("revoga pela escola só com o motivo", async () => {
    render(<RevokeConsent id="c1" name="Lia Souza" />);
    await userEvent.click(
      screen.getByRole("button", { name: "Revogar o consentimento de Lia Souza" }),
    );
    const dialog = screen.getByRole("alertdialog");
    expect(within(dialog).getByRole("button", { name: "Revogar" })).toBeDisabled();
    await userEvent.type(within(dialog).getByLabelText("Quem pediu e como"), "Mãe, por carta");
    respond = () => problem("validation_error", "x", { reason: ["Informe quem pediu."] });
    await userEvent.click(within(dialog).getByRole("button", { name: "Revogar" }));
    expect(await within(dialog).findByText("Informe quem pediu.")).toBeInTheDocument();
    expect(calls.at(-1)!.url).toBe("/api/bff/privacy/consents/c1/revoke");
  });
});

describe("portal", () => {
  it("envia o pedido do aluno e mostra o protocolo", async () => {
    const { container } = render(<PortalRequestForm data={portal} />);
    expect(screen.getByText("A escola responde em até 15 dias.")).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText("De quem são os dados"), "p1");
    await userEvent.selectOptions(screen.getByLabelText("O que você precisa"), "erasure");
    expect(screen.getByText("Alguns dados podem ser mantidos")).toBeInTheDocument();
    await expectAccessible(container);
    respond = () => jsonResponse(portalRequest(), 201);
    await userEvent.click(screen.getByRole("button", { name: "Enviar pedido" }));
    expect(body()).toEqual({ person_id: "p1", kind: "erasure", details: "" });
    expect(await screen.findByText(/Protocolo LGPD-ABCD2345/)).toBeInTheDocument();
  });

  it("mostra no campo o erro de falta de explicação", async () => {
    render(<PortalRequestForm data={portal} />);
    await userEvent.selectOptions(screen.getByLabelText("O que você precisa"), "correction");
    respond = () => problem("validation_error", "x", { details: ["Explique o que você precisa."] });
    await userEvent.click(screen.getByRole("button", { name: "Enviar pedido" }));
    expect(await screen.findByText("Explique o que você precisa.")).toBeInTheDocument();
    expect(screen.getByLabelText("Detalhes")).toHaveAttribute("aria-invalid", "true");
  });

  it("lista pedidos com resposta, prazo e arquivos", async () => {
    const running = portalRequest({
      id: "r2",
      status: "open",
      resolution: "",
      can_download: false,
      closed_at: null,
      result_expires_at: null,
    });
    const { container, rerender } = render(
      <PortalRequests requests={[portalRequest(), running]} />,
    );
    expect(screen.getByText("Segue o relatório.")).toBeInTheDocument();
    expect(screen.getByText("Resposta até 04/01/2027.")).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: /Baixar em PDF/ })).toHaveLength(1);
    await expectAccessible(container);
    rerender(<PortalRequests requests={[]} />);
    expect(screen.getByText("Você ainda não fez nenhum pedido.")).toBeInTheDocument();
  });

  it("baixa pelo endereço temporário e mostra a falha", async () => {
    const open = vi.fn();
    vi.stubGlobal("open", open);
    render(<FileButtons path="privacy/portal/requests/r1" protocol="LGPD-1" />);
    respond = () => jsonResponse({ url: "/api/v1/documents/x", expires_in: 60, filename: "a.pdf" });
    await userEvent.click(screen.getByRole("button", { name: /Baixar em PDF/ }));
    expect(calls.at(-1)!.url).toBe("/api/bff/privacy/portal/requests/r1/files/pdf");
    expect(open).toHaveBeenCalledWith("/api/bff/documents/x", "_blank", "noopener");
    respond = () => problem("privacy_file_not_found", "O arquivo não está mais disponível.");
    await userEvent.click(screen.getByRole("button", { name: /outro sistema/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("não está mais disponível");
  });

  it("autoriza e revoga", async () => {
    const { container, rerender } = render(<PortalConsents consents={[consent()]} />);
    expect(screen.getByText("Não autorizado")).toBeInTheDocument();
    await expectAccessible(container);
    await userEvent.click(screen.getByRole("button", { name: /^Autorizar/ }));
    expect(body()).toEqual({ term_id: "t1", person_id: "p1" });

    const given = { consent_id: "c1", granted_at: "2026-12-20T12:00:00Z" };
    rerender(<PortalConsents consents={[consent({ ...given, is_active: false })]} />);
    await userEvent.click(screen.getByRole("button", { name: /^Revogar/ }));
    const dialog = screen.getByRole("alertdialog");
    expect(dialog).toHaveTextContent("não é mais oferecido");
    await userEvent.click(within(dialog).getByRole("button", { name: "Revogar" }));
    expect(calls.at(-1)!.url).toBe("/api/bff/privacy/portal/consents/c1/revoke");

    rerender(<PortalConsents consents={[]} />);
    expect(container).toBeEmptyDOMElement();
  });
});

describe("outras telas", () => {
  it("a anonimização pelo cadastro explica o impedimento", async () => {
    render(<AnonymizePerson personId="p1" name="Rita" />);
    respond = () => problem("person_has_active_links", "x", { blockers: ["open_installments"] });
    await userEvent.click(screen.getByRole("button", { name: "Anonimizar" }));
    await userEvent.type(screen.getByLabelText("Motivo e protocolo do pedido"), "Pedido 1");
    await userEvent.click(screen.getByRole("button", { name: "Anonimizar definitivamente" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Tem parcela em aberto");
  });

  it("o início destaca o pedido fora do prazo", () => {
    const build = (running: number, overdue: number) =>
      buildDashboard({
        today: "2026-12-26",
        privacyRequests: { running, overdue, next_due_date: "2027-01-04" },
      }).actions;
    expect(build(0, 0)).toEqual([]);
    expect(build(2, 0)[0]).toMatchObject({
      tone: "warning",
      title: "2 pedidos de titular em aberto",
      detail: "O próximo prazo vence em 04/01/2027.",
    });
    expect(build(2, 1)[0]).toMatchObject({
      tone: "danger",
      title: "1 pedido de titular fora do prazo",
      href: "/app/privacidade?status=overdue",
    });
  });
});
