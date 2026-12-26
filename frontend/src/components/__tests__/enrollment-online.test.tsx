import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { PreEnrollmentPortal } from "@/components/enrollment/pre-enrollment-form";
import {
  PreEnrollmentDocuments,
  PreEnrollmentReview,
} from "@/components/enrollment/pre-enrollment-review";
import {
  CampaignDialog,
  CloseCampaignButton,
} from "@/components/enrollment/re-enrollment-campaign";
import { ReEnrollmentCard } from "@/components/portal/re-enrollment";
import type { components } from "@/lib/api/schema";
import { buildDashboard } from "@/lib/dashboard";
import { campaignState, preEnrollmentStatus, renewalSituation } from "@/lib/enrollment";
import { isAreaAllowed, isProtectedPath, isPublicPath } from "@/lib/routing";
import { axeViolations, formatViolations } from "@/test/axe";
import { jsonResponse } from "@/test/jwt";

const nav = vi.hoisted(() => ({ push: vi.fn(), refresh: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => nav }));

type S = components["schemas"];

const calls: { url: string; method: string; body: unknown }[] = [];
let respond: (url: string) => Response = () => jsonResponse({});

beforeEach(() => {
  calls.length = 0;
  respond = () => jsonResponse({});
  nav.push.mockReset();
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      calls.push({ url, method: init?.method ?? "GET", body: init?.body });
      return respond(url);
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

const problem = (detail: string, status = 409, errors = {}) =>
  jsonResponse({ title: "Erro", status, code: "x", detail, errors }, status);
const posted = () => calls.filter((c) => c.method !== "GET");
const json = () => JSON.parse(String(posted().at(-1)?.body));

const UNITS: S["OfferUnit"][] = [
  {
    id: "u1",
    name: "Centro",
    periods: [
      {
        id: "p1",
        name: "Ano 2027",
        levels: [
          {
            id: "l1",
            name: "1º ano",
            program_name: "Fundamental",
            shifts: [{ value: "morning", label: "Manhã" }],
          },
        ],
      },
    ],
  },
  { id: "u2", name: "Norte", periods: [{ id: "p2", name: "Ano 2028", levels: [] }] },
];

const DRAFT: S["PreEnrollmentCreated"] = {
  protocol: "ABCD2345",
  access_code: "AAAABBBBCCCC",
  status: "draft",
  student_first_name: "Nina",
  level_name: "1º ano",
  submitted_at: null,
  documents: [{ kind: "rg", kind_label: "RG", holder: "student", is_sent: false }],
};

const pdf = () => new File(["%PDF-"], "rg.pdf", { type: "application/pdf" });

describe("Pré-matrícula pública", () => {
  it("preenche, envia documento e envia para análise", async () => {
    const { container } = render(<PreEnrollmentPortal units={UNITS} />);
    expect(formatViolations(await axeViolations(container))).toBe("");
    const next = screen.getByRole("button", { name: "Continuar" });
    expect(next).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Série"), { target: { value: "l1" } });
    fireEvent.change(screen.getByLabelText(/Turno/), { target: { value: "morning" } });
    fireEvent.change(screen.getByLabelText("Nome completo do aluno"), {
      target: { value: "Nina Prado" },
    });
    await userEvent.click(screen.getByRole("checkbox"));
    respond = () => jsonResponse(DRAFT, 201);
    await userEvent.click(next);
    expect(await screen.findByText("AAAABBBBCCCC")).toBeInTheDocument();
    expect(json()).toMatchObject({
      unit_id: "u1",
      academic_period_id: "p1",
      level_id: "l1",
      preferred_shift: "morning",
      student_name: "Nina Prado",
      relationship: "mother",
    });
    expect(screen.getByRole("button", { name: "Enviar para análise" })).toBeDisabled();

    respond = () =>
      jsonResponse({ ...DRAFT, documents: [{ ...DRAFT.documents[0], is_sent: true }] });
    await userEvent.upload(screen.getByLabelText("RG (aluno)"), pdf());
    expect(await screen.findByText("Enviado")).toBeInTheDocument();
    const form = posted().at(-1)?.body as FormData;
    expect([form.get("protocol"), form.get("kind")]).toEqual(["ABCD2345", "rg"]);
    expect(posted().at(-1)?.url).not.toContain("ABCD2345");

    respond = () => jsonResponse({ ...DRAFT, status: "submitted", documents: [] });
    await userEvent.click(screen.getByRole("button", { name: "Enviar para análise" }));
    expect(await screen.findByText("Pré-matrícula enviada")).toBeInTheDocument();
  });

  it("mostra o erro no campo e troca de unidade", async () => {
    render(<PreEnrollmentPortal units={UNITS} />);
    fireEvent.change(screen.getByLabelText("Série"), { target: { value: "l1" } });
    await userEvent.click(screen.getByRole("checkbox"));
    respond = () => problem("CPF inválido.", 422, { guardian_cpf: ["CPF inválido."] });
    await userEvent.click(screen.getByRole("button", { name: "Continuar" }));
    await waitFor(() =>
      expect(screen.getByLabelText("Seu CPF")).toHaveAttribute("aria-invalid", "true"),
    );
    fireEvent.change(screen.getByLabelText("Unidade"), { target: { value: "u2" } });
    expect(screen.getByLabelText("Período letivo")).toHaveValue("p2");
    fireEvent.change(screen.getByLabelText("Período letivo"), { target: { value: "p2" } });
    expect(screen.getByRole("button", { name: "Continuar" })).toBeDisabled();
  });

  it.each([
    ["rejected", "Pré-matrícula não aceita"],
    ["converted", "Pré-matrícula aceita"],
  ])("acompanha pelo protocolo: %s", async (status, title) => {
    render(<PreEnrollmentPortal units={[]} />);
    expect(screen.getByText("Pré-matrículas fechadas")).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("Protocolo"), "ABCD2345");
    await userEvent.type(screen.getByLabelText("Código de acesso"), "AAAABBBBCCCC");
    respond = () => jsonResponse({ ...DRAFT, status, documents: [] });
    await userEvent.click(screen.getByRole("button", { name: "Consultar" }));
    expect(await screen.findByText(title)).toBeInTheDocument();
    expect(screen.queryByText("AAAABBBBCCCC")).toBeNull();
  });

  it("explica o limite de tentativas", async () => {
    render(<PreEnrollmentPortal units={UNITS} />);
    await userEvent.click(screen.getByRole("button", { name: "Continuar ou acompanhar" }));
    respond = () => problem("Throttled", 429);
    await userEvent.click(screen.getByRole("button", { name: "Consultar" }));
    expect(await screen.findByText(/Aguarde um minuto/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Nova pré-matrícula" }));
    expect(screen.getByLabelText("Série")).toBeInTheDocument();
  });

  it("a página é pública e não existe no Console", () => {
    expect(isPublicPath("/pre-matricula")).toBe(true);
    expect(isProtectedPath("/pre-matricula")).toBe(false);
    expect(
      isAreaAllowed({ kind: "tenant", host: "demo.alvorvia.test", slug: "x" }, "/pre-matricula"),
    ).toBe(true);
    expect(
      isAreaAllowed({ kind: "console", host: "console.alvorvia.test" }, "/pre-matricula"),
    ).toBe(false);
  });
});

const DETAIL: S["PreEnrollmentDetail"] = {
  id: "pe1",
  protocol: "ABCD2345",
  status: "submitted",
  student_name: "Nina Prado",
  guardian_name: "Olga Prado",
  unit_id: "u1",
  unit_name: "Centro",
  academic_period_id: "p1",
  period_name: "Ano 2027",
  level_name: "1º ano",
  submitted_at: "2026-12-24T10:00:00Z",
  level_id: "l1",
  preferred_shift: "",
  student_birth_date: "2020-01-01",
  student_cpf: "",
  guardian_cpf: "52998224725",
  guardian_email: "o@example.com",
  guardian_phone: "11988887777",
  relationship: "mother",
  decided_at: null,
  rejection_reason: "",
  enrollment_id: null,
  documents: [{ id: "d1", kind_label: "RG", holder: "student" }],
  student_matches: [],
  guardian_matches: [],
};

const group = (extra: Partial<S["ClassGroupOccupancy"]> = {}): S["ClassGroupOccupancy"] => ({
  id: "g1",
  name: "1º A",
  level_name: "1º ano",
  program_name: "Fundamental",
  education_level: "basic",
  status: "open",
  capacity: 30,
  taken: 1,
  available: 29,
  ...extra,
});

const pickGroup = async () => {
  await screen.findByRole("option", { name: /1º A/ });
  fireEvent.change(screen.getByLabelText("Turma"), { target: { value: "g1" } });
};

describe("Análise da Secretaria", () => {
  it("converte com o cadastro existente só depois da conferência", async () => {
    respond = () => jsonResponse([group()]);
    render(
      <PreEnrollmentReview
        canOverride={false}
        item={{
          ...DETAIL,
          guardian_matches: [
            { person_id: "gp", name: "Olga Antiga", by_cpf: true, registration_number: "" },
          ],
          student_matches: [
            { person_id: "sp", name: "Nina P.", by_cpf: false, registration_number: "2026A1" },
          ],
        }}
      />,
    );
    await pickGroup();
    fireEvent.change(screen.getByLabelText("Cadastro do aluno"), { target: { value: "sp" } });
    const convert = screen.getByRole("button", { name: "Converter em matrícula" });
    expect(convert).toBeDisabled();
    await userEvent.click(screen.getByLabelText(/Conferi/));
    await userEvent.click(screen.getByLabelText(/é responsável legal/));
    respond = () => jsonResponse({ ...DETAIL, enrollment_id: "e9" });
    await userEvent.click(convert);
    await waitFor(() => expect(nav.push).toHaveBeenCalledWith("/app/matriculas/e9"));
    expect(json()).toEqual({
      class_group_id: "g1",
      is_legal_guardian: true,
      confirm_matches: true,
      student_person_id: "sp",
      over_capacity_reason: "",
    });
  });

  it("turma lotada: bloqueia ou pede justificativa", async () => {
    respond = () => jsonResponse([group({ available: 0, taken: 30 })]);
    const { unmount } = render(<PreEnrollmentReview item={DETAIL} canOverride={false} />);
    await pickGroup();
    expect(screen.getByText("Turma lotada")).toBeInTheDocument();
    unmount();
    render(<PreEnrollmentReview item={DETAIL} canOverride />);
    await pickGroup();
    const convert = screen.getByRole("button", { name: "Converter em matrícula" });
    expect(convert).toBeDisabled();
    await userEvent.type(screen.getByLabelText("Justificativa da vaga excedente"), "Irmão");
    respond = () => problem("Falhou.");
    await userEvent.click(convert);
    expect(await screen.findByText("Falhou.")).toBeInTheDocument();
    expect(json().over_capacity_reason).toBe("Irmão");
  });

  it("recusa com motivo e abre documento", async () => {
    respond = () => jsonResponse([]);
    render(<PreEnrollmentReview item={DETAIL} canOverride={false} />);
    await userEvent.click(screen.getByRole("button", { name: "Recusar" }));
    const dialog = await screen.findByRole("alertdialog");
    await userEvent.type(screen.getByLabelText("Motivo"), "Documento ilegível");
    const confirm = dialog.querySelector("button:last-of-type") as HTMLButtonElement;
    await userEvent.click(confirm);
    await waitFor(() => expect(posted().at(-1)?.url).toContain("pre-enrollments/pe1/reject"));

    const open = vi.fn();
    vi.stubGlobal("open", open);
    respond = () => jsonResponse({ url: "/api/v1/files/x", expires_in: 60, filename: "rg.pdf" });
    render(<PreEnrollmentDocuments id="pe1" documents={DETAIL.documents} />);
    await userEvent.click(screen.getByRole("button", { name: "Abrir RG (aluno)" }));
    await waitFor(() =>
      expect(open).toHaveBeenCalledWith("/api/bff/files/x", "_blank", "noopener"),
    );
    respond = () => problem("Em verificação.");
    await userEvent.click(screen.getByRole("button", { name: "Abrir RG (aluno)" }));
    expect(await screen.findByText("Em verificação.")).toBeInTheDocument();
    render(<PreEnrollmentDocuments id="pe1" documents={[]} />);
    expect(screen.getByText("Nenhum documento anexado.")).toBeInTheDocument();
  });

  it("aparece no painel de início", () => {
    const actions = buildDashboard({ today: "2026-12-24", preEnrollments: [{ id: "a" }] }).actions;
    expect(actions.map((a) => a.title).join()).toMatch(/pré-matrícula em análise/);
  });
});

const PERIODS = [
  { id: "p1", name: "2026", unit_id: "u1", start_date: "2026-01-01", closed: false },
  { id: "p2", name: "2027", unit_id: "u1", start_date: "2027-01-01", closed: false },
  { id: "p3", name: "2028", unit_id: "u1", start_date: "2028-01-01", closed: true },
];

const CAMPAIGN: S["Campaign"] = {
  id: "c1",
  unit_id: "u1",
  unit_name: "Centro",
  from_period_name: "2026",
  to_period_name: "2027",
  opens_on: "2026-12-01",
  closes_on: "2026-12-31",
  state: "open",
  summary: {
    eligible: 1,
    not_started: 1,
    requested: 0,
    confirmed: 0,
    blocked_debt: 0,
    no_class: 0,
  },
};

describe("Campanha de rematrícula", () => {
  it("oferece só períodos seguintes abertos e cria", async () => {
    render(
      <CampaignDialog
        units={[{ id: "u1", name: "Centro" }]}
        periods={PERIODS}
        today="2026-12-24"
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Nova campanha" }));
    fireEvent.change(screen.getByLabelText("Unidade"), { target: { value: "u1" } });
    fireEvent.change(screen.getByLabelText("Alunos do período"), { target: { value: "p1" } });
    const target = screen.getByLabelText("Rematricular para");
    expect([...target.querySelectorAll("option")].map((o) => o.textContent)).toEqual([
      "Selecione",
      "2027",
    ]);
    fireEvent.change(target, { target: { value: "p2" } });
    fireEvent.change(screen.getByLabelText("Encerra em"), { target: { value: "2026-12-31" } });
    respond = () => jsonResponse(CAMPAIGN, 201);
    await userEvent.click(screen.getByRole("button", { name: "Salvar" }));
    await waitFor(() => expect(nav.push).toHaveBeenCalledWith("/app/matriculas/rematricula/c1"));
    expect(json()).toEqual({
      unit_id: "u1",
      from_period_id: "p1",
      to_period_id: "p2",
      opens_on: "2026-12-24",
      closes_on: "2026-12-31",
    });
  });

  it("altera o prazo, mostra erro e encerra", async () => {
    render(<CampaignDialog units={[]} periods={[]} today="2026-12-24" initial={CAMPAIGN} />);
    await userEvent.click(screen.getByRole("button", { name: "Alterar prazo" }));
    respond = () => problem("O encerramento já passou.", 422, { closes_on: ["Já passou."] });
    await userEvent.click(screen.getByRole("button", { name: "Salvar" }));
    expect(await screen.findByText("Já passou.")).toBeInTheDocument();
    expect(posted().at(-1)?.method).toBe("PUT");
    await userEvent.click(screen.getByRole("button", { name: "Cancelar" }));

    render(<CloseCampaignButton id="c1" />);
    await userEvent.click(screen.getByRole("button", { name: "Encerrar campanha" }));
    respond = () => jsonResponse(CAMPAIGN);
    await userEvent.click(await screen.findByRole("button", { name: "Encerrar" }));
    await waitFor(() => expect(posted().at(-1)?.url).toContain("re-enrollment-campaigns/c1/close"));
  });
});

const OFFER: S["PortalReEnrollment"] = {
  student_id: "s1",
  student_name: "Lia",
  period_name: "2027",
  current_level_name: "1º ano",
  closes_on: "2026-12-31",
  situation: "not_started",
  class_groups: [
    {
      id: "g1",
      name: "2º A",
      level_name: "2º ano",
      shift_label: "Manhã",
      has_seats: true,
      payment_plans: [],
    },
    {
      id: "g2",
      name: "2º B",
      level_name: "2º ano",
      shift_label: "Tarde",
      has_seats: false,
      payment_plans: [],
    },
  ],
  enrollment: null,
};

const RENEWAL: S["RenewalEnrollment"] = {
  id: "e1",
  class_group_name: "2º A",
  status: "pending",
  payment_plan: null,
  documents: [
    {
      requirement_id: "r1",
      kind_label: "RG",
      person_name: "Lia",
      status: "missing",
      can_send: true,
    },
    {
      requirement_id: "r2",
      kind_label: "CPF",
      person_name: "Rita",
      status: "verified",
      can_send: false,
    },
  ],
  contract_required: true,
  contract_status: "sent",
};

describe("Rematrícula no portal", () => {
  it("pede a rematrícula em turma com vaga", async () => {
    const { container } = render(<ReEnrollmentCard offer={OFFER} />);
    expect(formatViolations(await axeViolations(container))).toBe("");
    expect(screen.getByRole("radio", { name: /2º B/ })).toBeDisabled();
    await userEvent.click(screen.getByRole("radio", { name: /2º A/ }));
    await userEvent.click(screen.getByRole("checkbox"));
    respond = () => problem("A turma está sem vagas.");
    await userEvent.click(screen.getByRole("button", { name: "Pedir rematrícula" }));
    expect(await screen.findByText("A turma está sem vagas.")).toBeInTheDocument();
    expect(json()).toEqual({ student_id: "s1", class_group_id: "g1" });
  });

  const PLAN: S["PlanOffer"] = {
    id: "p12",
    name: "Anual",
    version: "v1",
    total_amount: "100.00",
    first_on_enrollment: false,
    punctuality_pct: "5.00",
    installments: [
      { sequence: 1, due_date: "2027-01-10", amount: "33.33" },
      { sequence: 2, due_date: "2027-02-10", amount: "33.33" },
      { sequence: 3, due_date: "2027-03-10", amount: "33.34" },
    ],
  };
  const CASH: S["PlanOffer"] = {
    ...PLAN,
    id: "p1",
    name: "À vista",
    version: "v2",
    total_amount: "90.00",
    first_on_enrollment: true,
    punctuality_pct: "0.00",
    installments: [{ sequence: 1, due_date: "2026-12-26", amount: "90.00" }],
  };
  const priced = (payment_plans: S["PlanOffer"][]): S["PortalReEnrollment"] => ({
    ...OFFER,
    class_groups: [{ ...OFFER.class_groups[0]!, payment_plans }],
  });

  it("escolhe o plano de pagamento e recarrega os valores que mudaram", async () => {
    nav.refresh.mockReset();
    const { container } = render(<ReEnrollmentCard offer={priced([PLAN, CASH])} />);
    expect(screen.queryByText("Plano de pagamento")).toBeNull();
    await userEvent.click(screen.getByRole("radio", { name: /2º A/ }));
    await userEvent.click(screen.getByRole("checkbox", { name: /com este plano de pagamento/ }));
    const send = screen.getByRole("button", { name: "Pedir rematrícula" });
    expect(send).toBeDisabled();
    expect(screen.getByText(/A primeira vence em 10\/01\/2027\. Desconto de 5%/)).toBeVisible();
    expect(screen.getByText(/Vence quando a escola confirmar\./)).toBeVisible();
    expect(screen.getByRole("list", { name: "Parcelas de Anual", hidden: true })).toHaveTextContent(
      /10\/03\/2027R\$\s33,34/,
    );
    expect(formatViolations(await axeViolations(container))).toBe("");
    await userEvent.click(screen.getByRole("radio", { name: /À vista.*90,00 em 1 parcela/ }));
    respond = () =>
      jsonResponse(
        {
          type: "about:blank",
          title: "x",
          status: 409,
          code: "payment_plan_changed",
          detail: "Mudou.",
        },
        409,
      );
    await userEvent.click(send);
    expect(await screen.findByText("Mudou.")).toBeInTheDocument();
    expect(json()).toEqual({
      student_id: "s1",
      class_group_id: "g1",
      payment_plan_id: "p1",
      payment_plan_version: "v2",
    });
    await waitFor(() => expect(nav.refresh).toHaveBeenCalledTimes(1));
  });

  it("com um só plano, mostra os valores sem pedir escolha", async () => {
    render(<ReEnrollmentCard offer={priced([{ ...PLAN, first_on_enrollment: true }])} />);
    await userEvent.click(screen.getByRole("radio", { name: /2º A/ }));
    expect(screen.getAllByRole("radio")).toHaveLength(1);
    expect(screen.getByText("Na confirmação")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("checkbox"));
    await userEvent.click(screen.getByRole("button", { name: "Pedir rematrícula" }));
    await waitFor(() =>
      expect(json()).toMatchObject({ payment_plan_id: "p12", payment_plan_version: "v1" }),
    );
  });

  it("mostra o plano pedido e, depois da confirmação, só o nome", () => {
    const enrollment = { ...RENEWAL, payment_plan: PLAN };
    const { rerender } = render(
      <ReEnrollmentCard offer={{ ...OFFER, situation: "requested", enrollment }} />,
    );
    expect(screen.getByText(/, 3x de R\$\s33,33\. As parcelas são geradas/)).toBeInTheDocument();
    rerender(
      <ReEnrollmentCard
        offer={{
          ...OFFER,
          situation: "confirmed",
          enrollment: { ...enrollment, status: "active" },
        }}
      />,
    );
    expect(screen.getByText("Anual")).toBeInTheDocument();
    expect(screen.queryByText(/As parcelas são geradas/)).toBeNull();
  });

  it("acompanha documentos e contrato", async () => {
    const open = vi.fn();
    vi.stubGlobal("open", open);
    render(
      <ReEnrollmentCard
        offer={{ ...OFFER, situation: "requested", class_groups: [], enrollment: RENEWAL }}
      />,
    );
    await userEvent.upload(screen.getByLabelText(/RG/), pdf());
    await waitFor(() => expect(posted().at(-1)?.url).toContain("re-enrollments/e1/documents/r1"));
    respond = () => jsonResponse({ url: "https://s3/x", expires_in: 60, filename: "c.pdf" });
    await userEvent.click(screen.getByRole("button", { name: "Abrir contrato" }));
    await waitFor(() => expect(open).toHaveBeenCalledWith("https://s3/x", "_blank", "noopener"));
  });

  it.each([
    ["signed", "Contrato assinado."],
    ["queued", /sendo enviado/],
    [null, /secretaria vai preparar/],
  ] as const)("texto do contrato: %s", (contract_status, text) => {
    render(
      <ReEnrollmentCard
        offer={{
          ...OFFER,
          situation: "confirmed",
          enrollment: { ...RENEWAL, status: "active", documents: [], contract_status },
        }}
      />,
    );
    expect(screen.getByText(text)).toBeInTheDocument();
    expect(screen.getByText(/Rematrícula confirmada/)).toBeInTheDocument();
  });

  it("explica débito e falta de turma", () => {
    render(<ReEnrollmentCard offer={{ ...OFFER, situation: "blocked_debt" }} />);
    expect(screen.getByText("Há parcela vencida em aberto")).toBeInTheDocument();
    render(<ReEnrollmentCard offer={{ ...OFFER, situation: "no_class" }} />);
    expect(screen.getByText(/Ainda não há turma aberta/)).toBeInTheDocument();
  });

  it("rótulos desconhecidos aparecem como vieram", () => {
    expect([preEnrollmentStatus, campaignState, renewalSituation].map((f) => f("x").label)).toEqual(
      ["x", "x", "x"],
    );
  });
});
