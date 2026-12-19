import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  AddressesEditor,
  ContactsEditor,
  EmergencyContactsEditor,
} from "@/components/people/contacts";
import { DocumentsPanel } from "@/components/people/documents-panel";
import { HealthPanel } from "@/components/people/health-panel";
import { AnonymizePerson, PersonPhoto } from "@/components/people/person-extras";
import { PersonForm } from "@/components/people/person-form";
import { StaffForm, TeacherForm } from "@/components/people/roles-panel";
import { StudentPanel } from "@/components/people/student-panel";
import type { components } from "@/lib/api/schema";
import { axeViolations, formatViolations } from "@/test/axe";
import { jsonResponse } from "@/test/jwt";
import { routerMock } from "@/test/mocks/next-navigation";

type S = components["schemas"];

const calls: { url: string; method: string; body: unknown }[] = [];

function stubFetch(handler: (url: string, method: string) => Response = () => jsonResponse({})) {
  calls.length = 0;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      const method = init?.method ?? "GET";
      const raw = init?.body;
      const body = typeof raw === "string" ? JSON.parse(raw) : raw;
      calls.push({ url, method, body });
      return handler(url, method);
    }),
  );
}

const problem = (
  status: number,
  code: string,
  detail: string,
  errors: Record<string, string[]> = {},
) => jsonResponse({ type: "about:blank", title: "Erro", status, code, detail, errors }, status);

beforeEach(() => {
  vi.spyOn(routerMock, "refresh");
  vi.spyOn(routerMock, "push");
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const PERSON: S["PersonDetail"] = {
  id: "p1",
  full_name: "Ana Souza",
  social_name: "",
  display_name: "Ana Souza",
  birth_date: "2016-03-10",
  is_minor: true,
  sex: "female",
  race_color: "not_declared",
  nationality: "BR",
  birth_city_ibge: "",
  birth_state: "",
  cpf: null,
  rg_number: "",
  rg_issuer: "",
  rg_state: "",
  mother_name: "Maria Souza",
  father_name: "",
  email: "",
  roles: ["student"],
  contacts: [{ id: "c1", kind: "mobile", value: "11988887777", is_primary: true }],
  addresses: [],
  emergency_contacts: [
    { id: "e1", name: "Avó", relationship: "Avó", phone: "1133334444", priority: 1 },
  ],
  student: {
    id: "s1",
    registration_number: "2026CENTRO00001",
    unit_id: "u1",
    status: "prospect",
    is_complete: false,
  },
  teacher_id: null,
  staff_id: null,
  has_photo: false,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
};

const STUDENT: S["Student"] = {
  id: "s1",
  person: { id: "p1", display_name: "Ana Souza", birth_date: "2016-03-10" },
  registration_number: "2026CENTRO00001",
  unit_id: "u1",
  status: "prospect",
  is_complete: false,
  pending: ["legal_guardian_missing"],
  previous_school: "",
  inep_student_code: "",
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
};

const UNITS: S["UnitOption"][] = [
  { id: "u1", code: "C", name: "Centro", offers_basic: true, offers_higher: false },
];

describe("PersonForm", () => {
  it("creates a person and opens the record", async () => {
    stubFetch(() => jsonResponse({ ...PERSON, id: "new" }, 201));
    render(<PersonForm canEditIdentity />);
    await userEvent.type(screen.getByLabelText("Nome civil"), "Ana Souza");
    await userEvent.click(screen.getByRole("button", { name: "Cadastrar pessoa" }));
    expect(calls[0]).toMatchObject({ url: "/api/bff/people", method: "POST" });
    expect((calls[0]?.body as Record<string, unknown>).cpf).toBeNull();
    await waitFor(() => expect(routerMock.push).toHaveBeenCalledWith("/app/pessoas/new"));
  });

  it("offers the existing record on CPF conflict and confirms possible duplicates", async () => {
    stubFetch(() =>
      problem(409, "person_cpf_exists", "CPF já existe", { existing_person_id: ["p9"] }),
    );
    const { unmount } = render(<PersonForm canEditIdentity />);
    await userEvent.type(screen.getByLabelText("Nome civil"), "Ana");
    await userEvent.click(screen.getByRole("button", { name: "Cadastrar pessoa" }));
    expect(await screen.findByRole("link", { name: "Abrir cadastro existente" })).toHaveAttribute(
      "href",
      "/app/pessoas/p9",
    );
    unmount();

    let first = true;
    stubFetch(() => {
      if (first) {
        first = false;
        return problem(409, "person_possible_duplicate", "Possível duplicidade", {
          existing_person_id: ["p8"],
        });
      }
      return jsonResponse({ ...PERSON, id: "p10" }, 201);
    });
    render(<PersonForm canEditIdentity />);
    await userEvent.type(screen.getByLabelText("Nome civil"), "Ana");
    await userEvent.click(screen.getByRole("button", { name: "Cadastrar pessoa" }));
    await userEvent.click(await screen.findByRole("button", { name: "Criar mesmo assim" }));
    expect((calls[1]?.body as Record<string, unknown>).confirm_duplicate).toBe(true);
  });

  it("keeps masked identity when the user cannot see documents", async () => {
    stubFetch(() => jsonResponse(PERSON));
    render(<PersonForm initial={{ ...PERSON, cpf: "*********25" }} canEditIdentity={false} />);
    expect(screen.getByLabelText(/CPF/)).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Salvar dados pessoais" }));
    expect(calls[0]).toMatchObject({ url: "/api/bff/people/p1", method: "PUT" });
    expect((calls[0]?.body as Record<string, unknown>).cpf).toBe("*********25");
  });
});

describe("contacts", () => {
  it("saves contacts and fills the address from the CEP", async () => {
    stubFetch((url) =>
      url.includes("address-lookup")
        ? jsonResponse({
            postal_code: "01310100",
            street: "Avenida Paulista",
            district: "Bela Vista",
            city_name: "São Paulo",
            city_ibge_code: "3550308",
            state: "SP",
          })
        : jsonResponse(PERSON),
    );
    render(
      <>
        <ContactsEditor person={PERSON} canEdit />
        <AddressesEditor person={PERSON} canEdit />
        <EmergencyContactsEditor person={PERSON} canEdit />
      </>,
    );
    await userEvent.click(screen.getByRole("button", { name: "Salvar contatos" }));
    expect(calls[0]).toMatchObject({ url: "/api/bff/people/p1/contacts", method: "PUT" });

    await userEvent.click(screen.getByRole("button", { name: "Adicionar endereço" }));
    await userEvent.type(screen.getByLabelText("CEP"), "01310-100");
    await userEvent.click(screen.getByRole("button", { name: "Buscar endereço pelo CEP" }));
    expect(await screen.findByDisplayValue("Avenida Paulista")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Salvar endereços" }));
    const saved = calls.at(-1)?.body as { addresses: { city_name: string; is_primary: boolean }[] };
    expect(saved.addresses[0]).toMatchObject({ city_name: "São Paulo", is_primary: true });

    await userEvent.click(screen.getByRole("button", { name: "Salvar contatos de emergência" }));
    expect(calls.at(-1)?.url).toBe("/api/bff/people/p1/emergency-contacts");
  });

  it("reads contacts without editing rights", () => {
    render(
      <>
        <ContactsEditor person={PERSON} canEdit={false} />
        <AddressesEditor person={PERSON} canEdit={false} />
        <EmergencyContactsEditor person={PERSON} canEdit={false} />
      </>,
    );
    expect(screen.getByText(/\(11\) 98888-7777/)).toBeInTheDocument();
    expect(screen.getByText("Nenhum endereço cadastrado.")).toBeInTheDocument();
    expect(screen.getByText(/Avó \(Avó\)/)).toBeInTheDocument();
  });
});

describe("StudentPanel", () => {
  const props = {
    personId: "p1",
    isMinor: true,
    guardians: [] as S["Guardianship"][],
    pickups: [] as S["Pickup"][],
    accommodations: [] as S["Accommodation"][],
    units: UNITS,
    canManage: true,
    canManageAccommodations: true,
  };

  it("creates the student role", async () => {
    stubFetch(() => jsonResponse(STUDENT, 201));
    render(<StudentPanel {...props} student={null} />);
    await userEvent.click(screen.getByRole("button", { name: "Cadastrar como aluno" }));
    expect(calls[0]).toMatchObject({ url: "/api/bff/people/p1/student", method: "POST" });
  });

  it("shows pending items, links a guardian and adds pickups and accommodations", async () => {
    const people: S["PersonList"][] = [
      {
        id: "g1",
        full_name: "Maria Souza",
        social_name: "",
        display_name: "Maria Souza",
        birth_date: null,
        cpf: null,
        roles: [],
        registration_number: null,
      },
    ];
    stubFetch((url, method) => (method === "GET" ? jsonResponse(people) : jsonResponse({}, 201)));
    const { container } = render(<StudentPanel {...props} student={STUDENT} />);
    expect(screen.getByText("Cadastro incompleto")).toBeInTheDocument();
    expect(screen.getByText(/Falta responsável legal/)).toBeInTheDocument();
    expect(formatViolations(await axeViolations(container))).toBe("");

    await userEvent.click(screen.getByRole("button", { name: "Vincular responsável" }));
    await userEvent.type(screen.getByLabelText("Buscar pessoa"), "Maria");
    await userEvent.click(screen.getByRole("button", { name: "Buscar" }));
    await userEvent.click(await screen.findByRole("button", { name: /Maria Souza/ }));
    await userEvent.click(screen.getByRole("button", { name: "Vincular" }));
    const link = calls.find((c) => c.url.endsWith("/guardians"));
    expect(link?.body).toMatchObject({
      guardian_id: "g1",
      relationship: "mother",
      is_legal_guardian: true,
    });

    await userEvent.type(screen.getByLabelText("Nome do autorizado"), "Vizinha");
    await userEvent.click(screen.getAllByRole("button", { name: "Adicionar" })[0]!);
    expect(calls.some((c) => c.url.endsWith("/pickups"))).toBe(true);

    await userEvent.type(screen.getByLabelText("Nova adaptação"), "Tempo adicional");
    await userEvent.click(screen.getAllByRole("button", { name: "Adicionar" })[1]!);
    expect(calls.find((c) => c.url.endsWith("/accommodations"))?.body).toMatchObject({
      description: "Tempo adicional",
    });
  });

  it("lists guardians and removes a link after confirmation", async () => {
    stubFetch(() => new Response(null, { status: 204 }));
    const guardian: S["Guardianship"] = {
      id: "l1",
      student_id: "s1",
      guardian: { id: "g1", display_name: "Maria Souza", birth_date: null },
      relationship: "mother",
      is_legal_guardian: true,
      is_pedagogical: true,
      is_financial: true,
      lives_with_student: true,
      access_restricted: false,
      restriction_reason: "",
      restriction_document_id: null,
      valid_from: null,
      valid_until: null,
    };
    render(
      <StudentPanel
        {...props}
        student={{ ...STUDENT, is_complete: true, pending: [] }}
        guardians={[guardian, { ...guardian, id: "l2", access_restricted: true }]}
        pickups={[
          {
            id: "k1",
            name: "Vizinha",
            document_number: "123",
            relationship: "Vizinha",
            valid_until: null,
            photo_document_id: null,
          },
        ]}
      />,
    );
    expect(screen.getByText("Restrito por decisão")).toBeInTheDocument();
    await userEvent.click(
      screen.getAllByRole("button", { name: "Remover vínculo de Maria Souza" })[0]!,
    );
    await userEvent.click(screen.getByRole("button", { name: "Remover vínculo" }));
    await waitFor(() =>
      expect(calls[0]).toMatchObject({ url: "/api/bff/people/guardianships/l1", method: "DELETE" }),
    );
    await userEvent.click(screen.getByRole("button", { name: "Remover autorização de Vizinha" }));
    expect(calls.at(-1)?.url).toBe("/api/bff/people/pickups/k1");
  });

  it("shows a read-only message for people without the role", () => {
    render(<StudentPanel {...props} student={null} canManage={false} />);
    expect(screen.getByText("Esta pessoa não é aluno.")).toBeInTheDocument();
  });
});

describe("HealthPanel", () => {
  const health: S["Health"] = {
    record: {
      blood_type: "O+",
      allergies: "Amendoim",
      continuous_medications: "",
      dietary_restrictions: "",
      health_plan_name: "",
      health_plan_number: "",
      clinical_notes: "",
      updated_at: "2026-01-01T00:00:00Z",
    },
    special_needs: [
      {
        id: "n1",
        category: "autism",
        diagnosis_description: "",
        cid_code: "F84.0",
        has_medical_report: true,
        report_document_id: null,
      },
    ],
  };

  it("requires a reason for read-only profiles and shows the data", async () => {
    let first = true;
    stubFetch(() => {
      if (first) {
        first = false;
        return problem(422, "health_reason_required", "Justifique", {
          reason: ["Mínimo de 10 caracteres."],
        });
      }
      return jsonResponse(health);
    });
    render(<HealthPanel personId="p1" canManage={false} />);
    await userEvent.click(screen.getByRole("button", { name: "Exibir dados de saúde" }));
    expect(await screen.findByText("Mínimo de 10 caracteres.")).toBeInTheDocument();
    await userEvent.type(
      screen.getByLabelText("Justificativa da consulta"),
      "Atendimento de emergência",
    );
    await userEvent.click(screen.getByRole("button", { name: "Exibir dados de saúde" }));
    expect(await screen.findByText("Amendoim")).toBeInTheDocument();
    expect(screen.getByText(/CID F84.0/)).toBeInTheDocument();
    expect(calls[1]?.body).toEqual({ reason: "Atendimento de emergência" });
  });

  it("lets the counselor edit the record and special needs", async () => {
    stubFetch((url, method) => {
      if (url.endsWith("/health/read")) return jsonResponse(health);
      if (method === "PUT") return jsonResponse(health.record);
      return jsonResponse({}, method === "DELETE" ? 200 : 201);
    });
    render(<HealthPanel personId="p1" canManage />);
    await userEvent.click(screen.getByRole("button", { name: "Exibir dados de saúde" }));
    await userEvent.click(await screen.findByRole("button", { name: "Salvar ficha de saúde" }));
    expect(calls.find((c) => c.method === "PUT")?.body).toMatchObject({ allergies: "Amendoim" });
    await userEvent.click(screen.getByRole("button", { name: "Adicionar necessidade" }));
    expect(calls.some((c) => c.url.endsWith("/special-needs"))).toBe(true);
    await userEvent.click(await screen.findByRole("button", { name: /Remover Transtorno/ }));
    expect(calls.some((c) => c.url.endsWith("/special-needs/n1"))).toBe(true);
  });
});

describe("DocumentsPanel", () => {
  const doc: S["PersonDocument"] = {
    id: "d1",
    kind: "rg",
    number: "12.345",
    issued_on: null,
    expires_on: "2020-01-01",
    is_expired: true,
    status: "pending",
    rejection_reason: "",
    verified_at: null,
    document_id: "doc1",
    current_version: {
      id: "v1",
      version: 1,
      original_filename: "rg.pdf",
      content_type: "application/pdf",
      size_bytes: 2048,
      scan_status: "clean",
      created_at: "2026-01-01T00:00:00Z",
    },
    created_at: "2026-01-01T00:00:00Z",
  };
  const props = {
    personId: "p1",
    canUpload: true,
    canReview: true,
    canUploadMedical: false,
    canReadMedicalWithoutReason: false,
  };

  it("uploads, reviews, opens and lists versions", async () => {
    const open = vi.spyOn(window, "open").mockReturnValue(null);
    stubFetch((url) => {
      if (url.endsWith("/download"))
        return jsonResponse({
          url: "/api/v1/documents/files/t/",
          expires_in: 300,
          filename: "rg.pdf",
        });
      if (url.endsWith("/versions")) return jsonResponse([doc.current_version]);
      return jsonResponse(doc, 201);
    });
    const { container } = render(<DocumentsPanel {...props} documents={[doc]} />);
    expect(screen.getByText(/Vencido em/)).toBeInTheDocument();
    expect(formatViolations(await axeViolations(container))).toBe("");

    const file = new File(["%PDF-1.7"], "rg.pdf", { type: "application/pdf" });
    await userEvent.upload(screen.getByLabelText(/^Arquivo/), file);
    await userEvent.click(screen.getByRole("button", { name: "Enviar" }));
    expect(calls[0]).toMatchObject({ url: "/api/bff/people/p1/documents", method: "POST" });

    await userEvent.click(screen.getByRole("button", { name: "Conferir RG" }));
    expect(calls.at(-1)?.body).toEqual({ approve: true });

    await userEvent.click(screen.getByRole("button", { name: "Abrir RG" }));
    await waitFor(() =>
      expect(open).toHaveBeenCalledWith("/api/bff/documents/files/t/", "_blank", "noopener"),
    );

    await userEvent.click(screen.getByRole("button", { name: "Versões de RG" }));
    expect(await screen.findByText(/v1 · rg.pdf/)).toBeInTheDocument();
  });

  it("rejects with a reason, asks justification for reports and deletes", async () => {
    vi.spyOn(window, "open").mockReturnValue(null);
    stubFetch((url) =>
      url.endsWith("/download")
        ? jsonResponse({ url: "https://bucket/x", expires_in: 300, filename: "l.pdf" })
        : jsonResponse(doc),
    );
    const report = {
      ...doc,
      id: "d2",
      kind: "medical_report" as const,
      status: "verified" as const,
    };
    render(<DocumentsPanel {...props} documents={[doc, report]} />);
    await userEvent.click(screen.getByRole("button", { name: "Rejeitar RG" }));
    await userEvent.type(screen.getByLabelText("Motivo"), "Imagem ilegível");
    await userEvent.click(screen.getByRole("button", { name: "Rejeitar" }));
    expect(calls.at(-1)?.body).toEqual({ approve: false, reason: "Imagem ilegível" });

    await userEvent.click(screen.getByRole("button", { name: "Abrir Laudo médico" }));
    await userEvent.type(screen.getByLabelText("Justificativa"), "Plano de atendimento");
    await userEvent.click(screen.getByRole("button", { name: "Abrir laudo" }));
    await waitFor(() =>
      expect(calls.at(-1)?.body).toEqual({ version_id: null, reason: "Plano de atendimento" }),
    );

    await userEvent.click(screen.getByRole("button", { name: "Excluir RG" }));
    await userEvent.click(screen.getByRole("button", { name: "Excluir documento" }));
    await waitFor(() =>
      expect(calls.at(-1)).toMatchObject({ url: "/api/bff/people/documents/d1", method: "DELETE" }),
    );
  });

  it("shows the empty state", () => {
    render(<DocumentsPanel {...props} canUpload={false} canReview={false} documents={[]} />);
    expect(screen.getByText("Nenhum documento anexado")).toBeInTheDocument();
    expect(screen.queryByText("Anexar documento")).not.toBeInTheDocument();
  });
});

describe("roles", () => {
  it("creates teacher with qualifications and staff", async () => {
    stubFetch(() => jsonResponse({}, 201));
    render(
      <>
        <TeacherForm personId="p1" teacher={null} canManage />
        <StaffForm personId="p1" staff={null} units={UNITS} canManage />
      </>,
    );
    await userEvent.click(screen.getByRole("button", { name: "Adicionar formação" }));
    await userEvent.type(screen.getByLabelText("Curso da formação 1"), "Pedagogia");
    await userEvent.type(screen.getByLabelText("Ano de conclusão da formação 1"), "2010");
    await userEvent.click(screen.getByRole("button", { name: "Cadastrar como professor" }));
    expect(calls[0]?.body).toMatchObject({
      qualifications: [{ course_name: "Pedagogia", completion_year: 2010 }],
    });

    await userEvent.type(screen.getByLabelText("Cargo"), "Coordenador");
    await userEvent.click(screen.getByRole("button", { name: "Cadastrar como funcionário" }));
    expect(calls[1]).toMatchObject({ url: "/api/bff/people/p1/staff", method: "POST" });
  });

  it("renders read-only roles", () => {
    const teacher: S["Teacher"] = {
      id: "t1",
      person: { id: "p1", display_name: "Ana", birth_date: null },
      highest_degree: "master",
      regime: "full_time",
      contracted_weekly_hours: "40.00",
      lattes_url: "",
      is_active: true,
      qualifications: [],
    };
    const staff: S["Staff"] = {
      id: "st1",
      person: { id: "p1", display_name: "Ana", birth_date: null },
      unit_id: "u1",
      job_title: "Coordenador",
      department: "Pedagógico",
      hired_on: null,
      is_active: true,
    };
    render(
      <>
        <TeacherForm personId="p1" teacher={teacher} canManage={false} />
        <StaffForm personId="p1" staff={staff} units={UNITS} canManage={false} />
      </>,
    );
    expect(screen.getByText("Mestrado")).toBeInTheDocument();
    expect(screen.getByText(/Coordenador · Pedagógico · Centro/)).toBeInTheDocument();
  });
});

describe("extras", () => {
  it("loads and replaces the photo", async () => {
    stubFetch((url, method) =>
      method === "GET"
        ? jsonResponse({ url: "/api/v1/documents/files/p/", expires_in: 300, filename: "f.png" })
        : jsonResponse(PERSON),
    );
    render(<PersonPhoto personId="p1" hasPhoto name="Ana" canEdit />);
    expect(await screen.findByRole("img", { name: "Foto de Ana" })).toHaveAttribute(
      "src",
      "/api/bff/documents/files/p/",
    );
    await userEvent.upload(
      screen.getByLabelText(/Trocar foto/),
      new File(["x"], "f.png", { type: "image/png" }),
    );
    await waitFor(() => expect(calls.some((c) => c.method === "PUT")).toBe(true));
  });

  it("explains blocked anonymization", async () => {
    stubFetch(() =>
      problem(422, "person_has_active_links", "Vínculo ativo", { blockers: ["active_student"] }),
    );
    render(<AnonymizePerson personId="p1" name="Ana" />);
    await userEvent.click(screen.getByRole("button", { name: "Anonimizar" }));
    await userEvent.type(screen.getByLabelText("Motivo e protocolo do pedido"), "Pedido 2026/001");
    await userEvent.click(screen.getByRole("button", { name: "Anonimizar definitivamente" }));
    expect(await screen.findByText(/tem vínculo ativo/)).toBeInTheDocument();
  });
});

describe("people branches", () => {
  it("shows generic and field errors", async () => {
    stubFetch(() => problem(500, "unexpected_error", "Falha inesperada"));
    render(<PersonForm canEditIdentity />);
    await userEvent.click(screen.getByRole("button", { name: "Cadastrar pessoa" }));
    expect(await screen.findByText("Falha inesperada")).toBeInTheDocument();
  });

  it("handles contact errors and invalid CEP", async () => {
    stubFetch((url) =>
      url.includes("address-lookup")
        ? problem(404, "postal_code_not_found", "CEP não encontrado")
        : problem(422, "validation_error", "Inválido", {
            "contacts.0.value": ["Telefone inválido."],
          }),
    );
    render(
      <>
        <ContactsEditor person={{ ...PERSON, contacts: [] }} canEdit />
        <AddressesEditor person={PERSON} canEdit />
      </>,
    );
    await userEvent.click(screen.getByRole("button", { name: "Adicionar contato" }));
    await userEvent.selectOptions(screen.getByLabelText("Tipo do contato 1"), "email");
    await userEvent.click(screen.getByLabelText("Principal"));
    await userEvent.click(screen.getByRole("button", { name: "Remover contato 1" }));
    await userEvent.click(screen.getByRole("button", { name: "Salvar contatos" }));
    expect(await screen.findByText(/Telefone inválido/)).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Adicionar endereço" }));
    await userEvent.click(screen.getByRole("button", { name: "Buscar endereço pelo CEP" }));
    expect(await screen.findByText("Informe o CEP com 8 dígitos.")).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("CEP"), "99999999");
    await userEvent.click(screen.getByRole("button", { name: "Buscar endereço pelo CEP" }));
    expect(await screen.findByText(/Preencha o endereço manualmente/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Remover" }));
  });

  it("edits existing roles and warns without units", async () => {
    stubFetch(() => jsonResponse({}));
    const teacher: S["Teacher"] = {
      id: "t1",
      person: { id: "p1", display_name: "Ana", birth_date: null },
      highest_degree: "master",
      regime: "full_time",
      contracted_weekly_hours: null,
      lattes_url: "",
      is_active: true,
      qualifications: [
        {
          id: "q1",
          degree: "master",
          course_name: "Educação",
          institution_name: "USP",
          completion_year: null,
        },
      ],
    };
    const staff: S["Staff"] = {
      id: "st1",
      person: { id: "p1", display_name: "Ana", birth_date: null },
      unit_id: "u9",
      job_title: "Auxiliar",
      department: "",
      hired_on: null,
      is_active: true,
    };
    render(
      <>
        <TeacherForm personId="p1" teacher={teacher} canManage />
        <StaffForm personId="p1" staff={staff} units={UNITS} canManage />
        <TeacherForm personId="p1" teacher={null} canManage={false} />
        <StaffForm personId="p1" staff={null} units={UNITS} canManage={false} />
        <StaffForm personId="p1" staff={staff} units={UNITS} canManage={false} />
        <StudentPanel
          personId="p1"
          isMinor={false}
          student={null}
          guardians={[]}
          pickups={[]}
          accommodations={null}
          units={[]}
          canManage
          canManageAccommodations={false}
        />
      </>,
    );
    await userEvent.click(screen.getByRole("button", { name: "Remover formação 1" }));
    await userEvent.click(screen.getByRole("button", { name: "Salvar dados do professor" }));
    expect(calls[0]).toMatchObject({ url: "/api/bff/people/teachers/t1", method: "PUT" });
    await userEvent.click(screen.getByRole("button", { name: "Salvar dados do funcionário" }));
    expect(calls[1]).toMatchObject({ url: "/api/bff/people/staff/st1", method: "PUT" });
    expect(screen.getByText("Esta pessoa não é professor.")).toBeInTheDocument();
    expect(screen.getByText("Esta pessoa não é funcionário.")).toBeInTheDocument();
    expect(screen.getByText(/outra unidade/)).toBeInTheDocument();
    expect(screen.getByText("Nenhuma unidade disponível")).toBeInTheDocument();
  });

  it("shows read-only health without a record and errors on save", async () => {
    stubFetch((url) =>
      url.endsWith("/health/read")
        ? jsonResponse({ record: null, special_needs: [] })
        : problem(422, "validation_error", "Inválido", {
            blood_type: ["Tipo sanguíneo inválido."],
          }),
    );
    const { unmount } = render(<HealthPanel personId="p1" canManage={false} />);
    await userEvent.type(screen.getByLabelText("Justificativa da consulta"), "Atendimento escolar");
    await userEvent.click(screen.getByRole("button", { name: "Exibir dados de saúde" }));
    expect(await screen.findByText("Ficha de saúde não preenchida.")).toBeInTheDocument();
    expect(screen.getByText("Nenhuma registrada.")).toBeInTheDocument();
    unmount();
    render(<HealthPanel personId="p1" canManage />);
    await userEvent.click(screen.getByRole("button", { name: "Exibir dados de saúde" }));
    await userEvent.click(await screen.findByRole("button", { name: "Salvar ficha de saúde" }));
    expect(await screen.findByText("Tipo sanguíneo inválido.")).toBeInTheDocument();
  });

  it("covers document states and medical-only uploads", async () => {
    stubFetch(() => problem(409, "document_scan_pending", "Em verificação"));
    const base: S["PersonDocument"] = {
      id: "d3",
      kind: "medical_report",
      number: "",
      issued_on: null,
      expires_on: "2099-01-01",
      is_expired: false,
      status: "rejected",
      rejection_reason: "Ilegível",
      verified_at: null,
      document_id: "doc3",
      current_version: {
        id: "v3",
        version: 2,
        original_filename: "l.pdf",
        content_type: "application/pdf",
        size_bytes: 10,
        scan_status: "pending",
        created_at: "2026-01-01T00:00:00Z",
      },
      created_at: "2026-01-01T00:00:00Z",
    };
    render(
      <DocumentsPanel
        personId="p1"
        documents={[
          base,
          {
            ...base,
            id: "d4",
            status: "verified",
            current_version: { ...base.current_version!, scan_status: "infected" },
          },
          { ...base, id: "d5", kind: "other", current_version: null, expires_on: null },
        ]}
        canUpload={false}
        canReview={false}
        canUploadMedical
        canReadMedicalWithoutReason
      />,
    );
    expect(screen.getAllByText("Ilegível").length).toBeGreaterThan(0);
    expect(screen.getAllByText(/em verificação/i).length).toBeGreaterThan(0);
    expect(screen.getAllByText(/bloqueado/i).length).toBeGreaterThan(0);
    const file = new File(["%PDF"], "n.pdf", { type: "application/pdf" });
    await userEvent.upload(screen.getAllByLabelText(/Nova versão de Laudo médico/)[0]!, file);
    await waitFor(() => expect(calls.some((c) => c.url.endsWith("/versions"))).toBe(true));
    expect(await screen.findByText("Em verificação")).toBeInTheDocument();
  });

  it("hides photo upload without rights", () => {
    stubFetch(() => jsonResponse({}));
    render(<PersonPhoto personId="p1" hasPhoto={false} name="Ana" canEdit={false} />);
    expect(screen.queryByText(/Enviar foto/)).not.toBeInTheDocument();
  });
});
