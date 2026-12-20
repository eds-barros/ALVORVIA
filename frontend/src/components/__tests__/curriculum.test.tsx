import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  DeleteButton,
  NewCurriculumDialog,
  ProgramFormDialog,
  ProgramUnitsForm,
  RoomFormDialog,
  SubjectFormDialog,
} from "@/components/curriculum/catalog";
import {
  CurriculumActions,
  CurriculumEditor,
  CurriculumHeaderDialog,
} from "@/components/curriculum/curriculum-editor";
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
      calls.push({ url, method, body: typeof raw === "string" ? JSON.parse(raw) : raw });
      return handler(url, method);
    }),
  );
}

const problem = (status: number, code: string, detail: string, errors = {}) =>
  jsonResponse({ type: "about:blank", title: "Erro", status, code, detail, errors }, status);

beforeEach(() => {
  vi.spyOn(routerMock, "refresh");
  vi.spyOn(routerMock, "push");
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const UNITS: S["UnitOption"][] = [
  { id: "u1", code: "NORTE", name: "Unidade Norte", offers_basic: true, offers_higher: false },
  { id: "u2", code: "FAC", name: "Faculdade", offers_basic: false, offers_higher: true },
];

const PROGRAM: S["Program"] = {
  id: "pr1",
  code: "EF1",
  name: "Fundamental I",
  education_level: "basic",
  stage: "elementary_early",
  degree_type: "",
  modality: "in_person",
  emec_course_code: "",
  is_active: true,
  unit_ids: ["u1"],
  curricula_count: 1,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
};

const SUBJECTS: S["Subject"][] = ["MAT", "POR", "HIS"].map((code, i) => ({
  id: `s${i}`,
  code,
  name: { MAT: "Matemática", POR: "Português", HIS: "História" }[code]!,
  knowledge_area: "",
  syllabus: "",
  is_active: true,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
}));

function detail(overrides: Partial<S["CurriculumDetail"]> = {}): S["CurriculumDetail"] {
  return {
    id: "c1",
    program_id: "pr1",
    program: { id: "pr1", code: "ADM", name: "Administração" },
    code: "ADM-2027",
    version: 1,
    status: "draft",
    valid_from_year: 2027,
    total_hours: null,
    min_credits_per_period: null,
    max_credits_per_period: null,
    lesson_duration_minutes: 50,
    activated_at: null,
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
    levels: [{ id: "l1", sequence: 1, name: "1º período", reference_age: null }],
    components: [
      {
        id: "k1",
        level_id: "l1",
        subject: { id: "s0", code: "MAT", name: "Matemática" },
        workload_hours: "60.00",
        credits: "4.00",
        kind: "mandatory",
        assessment_type: "numeric",
        counts_for_attendance: true,
        requisites: [],
      },
      {
        id: "k2",
        level_id: null,
        subject: { id: "s1", code: "POR", name: "Português" },
        workload_hours: "30.00",
        credits: null,
        kind: "optional",
        assessment_type: "concept",
        counts_for_attendance: false,
        requisites: [{ id: "r1", required_id: "k1", kind: "prerequisite" }],
      },
    ],
    activation_issues: ["No ensino superior, informe os créditos de todas as disciplinas."],
    ...overrides,
  };
}

describe("catalog forms", () => {
  it("creates a basic program and switches to degree for higher", async () => {
    stubFetch(() => jsonResponse({ ...PROGRAM, id: "new" }, 201));
    const { container } = render(<ProgramFormDialog />);
    await userEvent.click(screen.getByRole("button", { name: "Novo curso" }));
    expect(formatViolations(await axeViolations(container.ownerDocument.body))).toBe("");
    await userEvent.type(screen.getByLabelText("Código"), "EF1");
    await userEvent.type(screen.getByLabelText("Nome"), "Fundamental I");
    expect(screen.getByLabelText("Etapa")).toBeInTheDocument();
    expect(screen.queryByLabelText(/Código e-MEC/)).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Cadastrar curso" }));
    expect(calls[0]).toMatchObject({
      url: "/api/bff/curriculum/programs",
      method: "POST",
      body: { code: "EF1", education_level: "basic", stage: "elementary_early", degree_type: "" },
    });
    expect(routerMock.push).toHaveBeenCalledWith("/app/cursos/new");
  });

  it("keeps the level locked and shows field errors on edit", async () => {
    stubFetch(() => problem(422, "validation_error", "Inválido", { name: ["Informe o nome."] }));
    render(
      <ProgramFormDialog
        initial={{ ...PROGRAM, education_level: "higher", degree_type: "master", stage: "" }}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Editar curso" }));
    expect(screen.getByLabelText("Nível de ensino")).toBeDisabled();
    expect(screen.getByLabelText("Grau")).toHaveValue("master");
    await userEvent.type(screen.getByLabelText(/Código e-MEC/), "123");
    await userEvent.click(screen.getByRole("button", { name: "Salvar" }));
    expect(calls[0]).toMatchObject({ url: "/api/bff/curriculum/programs/pr1", method: "PUT" });
    expect(await screen.findByText("Informe o nome.")).toBeInTheDocument();
  });

  it("saves program units of the same level only", async () => {
    stubFetch(() => jsonResponse(PROGRAM));
    render(<ProgramUnitsForm program={PROGRAM} units={UNITS} canManage />);
    expect(screen.queryByLabelText("Faculdade")).not.toBeInTheDocument();
    await userEvent.click(screen.getByLabelText("Unidade Norte"));
    await userEvent.click(screen.getByRole("button", { name: "Salvar unidades" }));
    expect(calls[0]).toMatchObject({ method: "PUT", body: { unit_ids: [] } });
    expect(await screen.findByText("Unidades salvas")).toBeInTheDocument();
  });

  it("reports unit errors and empty eligibility", async () => {
    stubFetch(() => problem(403, "unit_out_of_scope", "Você não tem permissão nesta unidade."));
    const { unmount } = render(<ProgramUnitsForm program={PROGRAM} units={UNITS} canManage />);
    await userEvent.click(screen.getByRole("button", { name: "Salvar unidades" }));
    expect(await screen.findByText("Você não tem permissão nesta unidade.")).toBeInTheDocument();
    unmount();
    render(<ProgramUnitsForm program={PROGRAM} units={[UNITS[1]!]} canManage={false} />);
    expect(screen.getByText(/Nenhuma unidade cadastrada oferta/)).toBeInTheDocument();
  });

  it("creates a curriculum draft", async () => {
    stubFetch(() => jsonResponse({ id: "c9" }, 201));
    render(<NewCurriculumDialog programId="pr1" level="higher" />);
    await userEvent.click(screen.getByRole("button", { name: "Nova matriz" }));
    expect(screen.getByText(/créditos e os requisitos/)).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("Código"), "ADM-2027");
    await userEvent.click(screen.getByRole("button", { name: "Criar rascunho" }));
    expect(calls[0]).toMatchObject({
      body: { program_id: "pr1", code: "ADM-2027", lesson_duration_minutes: 50 },
    });
    expect(routerMock.push).toHaveBeenCalledWith("/app/matrizes/c9");
  });

  it("creates and edits subjects", async () => {
    stubFetch(() => jsonResponse(SUBJECTS[0]));
    render(
      <>
        <SubjectFormDialog />
        <SubjectFormDialog initial={SUBJECTS[0]} />
      </>,
    );
    await userEvent.click(screen.getByRole("button", { name: "Nova disciplina" }));
    await userEvent.type(screen.getByLabelText("Código"), "ART");
    await userEvent.type(screen.getByLabelText("Nome"), "Artes");
    await userEvent.type(screen.getByLabelText(/Ementa/), "Linguagens");
    await userEvent.click(screen.getByLabelText("Disponível para novas matrizes"));
    await userEvent.click(screen.getByRole("button", { name: "Cadastrar disciplina" }));
    expect(calls[0]).toMatchObject({
      url: "/api/bff/curriculum/subjects",
      body: { code: "ART", syllabus: "Linguagens", is_active: false },
    });
    await userEvent.click(screen.getByRole("button", { name: "Editar Matemática" }));
    await userEvent.click(screen.getByRole("button", { name: "Salvar" }));
    expect(calls[1]).toMatchObject({ url: "/api/bff/curriculum/subjects/s0", method: "PUT" });
  });

  it("creates rooms with resources and edits keeping the unit", async () => {
    stubFetch(() => jsonResponse({}));
    const room: S["Room"] = {
      id: "r1",
      unit_id: "u1",
      code: "101",
      name: "Sala 101",
      kind: "classroom",
      capacity: 30,
      resources: ["projetor"],
      is_accessible: false,
      is_active: true,
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:00Z",
    };
    render(
      <>
        <RoomFormDialog units={UNITS} />
        <RoomFormDialog units={UNITS} initial={room} />
      </>,
    );
    await userEvent.click(screen.getByRole("button", { name: "Nova sala" }));
    await userEvent.type(screen.getByLabelText("Código"), "LAB");
    await userEvent.type(screen.getByLabelText("Nome"), "Laboratório");
    await userEvent.type(screen.getByLabelText(/Recursos/), "bancadas, pias");
    await userEvent.click(screen.getByLabelText("Acessível"));
    await userEvent.click(screen.getByRole("button", { name: "Cadastrar sala" }));
    expect(calls[0]).toMatchObject({
      body: { unit_id: "u1", resources: ["bancadas", "pias"], is_accessible: true, capacity: 30 },
    });
    await userEvent.click(screen.getByRole("button", { name: "Editar Sala 101" }));
    expect(screen.queryByLabelText("Unidade")).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Salvar" }));
    expect(calls[1]).toMatchObject({
      url: "/api/bff/curriculum/rooms/r1",
      body: { unit_id: "u1" },
    });
  });

  it("deletes with confirmation and shows the API reason", async () => {
    stubFetch(() => problem(409, "subject_in_use", "A disciplina está em uma matriz curricular."));
    render(
      <DeleteButton
        path="curriculum/subjects/s0"
        name="Matemática"
        consequence="Sai do catálogo."
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Excluir Matemática" }));
    expect(screen.getByText("Sai do catálogo.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Excluir" }));
    expect(calls[0]).toMatchObject({ url: "/api/bff/curriculum/subjects/s0", method: "DELETE" });
    expect(
      await screen.findByText("A disciplina está em uma matriz curricular."),
    ).toBeInTheDocument();
  });
});

describe("curriculum editor", () => {
  it("shows higher education groups, credits and requisites, accessibly", async () => {
    stubFetch(() => jsonResponse(detail()));
    const { container } = render(
      <CurriculumEditor curriculum={detail()} level="higher" canManage subjects={SUBJECTS} />,
    );
    expect(formatViolations(await axeViolations(container))).toBe("");
    expect(screen.getByRole("heading", { name: "Períodos e disciplinas" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Sem período ideal" })).toBeInTheDocument();
    expect(screen.getByText("Pré-requisito: Matemática")).toBeInTheDocument();
    expect(screen.getByText("sem frequência")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "Remover requisito" }));
    expect(calls[0]).toMatchObject({ url: "/api/bff/curriculum/requisites/r1", method: "DELETE" });

    await userEvent.click(screen.getByRole("button", { name: "Adicionar requisito a Matemática" }));
    await userEvent.selectOptions(screen.getByLabelText("Tipo"), "corequisite");
    await userEvent.click(screen.getByRole("button", { name: "Adicionar" }));
    expect(calls[1]).toMatchObject({
      url: "/api/bff/curriculum/components/k1/requisites",
      body: { required_id: "k2", kind: "corequisite" },
    });
  });

  it("adds levels and components with decimal input", async () => {
    stubFetch(() => jsonResponse(detail()));
    render(<CurriculumEditor curriculum={detail()} level="higher" canManage subjects={SUBJECTS} />);
    await userEvent.click(screen.getByRole("button", { name: "Adicionar período" }));
    expect(screen.getByLabelText("Ordem")).toHaveValue(2);
    await userEvent.type(screen.getByLabelText("Nome"), "2º período");
    await userEvent.click(screen.getByRole("button", { name: "Salvar" }));
    expect(calls[0]).toMatchObject({
      url: "/api/bff/curriculum/curricula/c1/levels",
      body: { sequence: 2, name: "2º período", reference_age: null },
    });

    await userEvent.click(screen.getByRole("button", { name: "Adicionar disciplina" }));
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByLabelText("Disciplina")).toHaveValue("s2");
    await userEvent.selectOptions(within(dialog).getByLabelText("Período ideal"), "");
    await userEvent.type(within(dialog).getByLabelText("Carga horária (h)"), "40,5");
    await userEvent.type(within(dialog).getByLabelText("Créditos"), "2");
    await userEvent.click(within(dialog).getByRole("button", { name: "Salvar" }));
    expect(calls[1]).toMatchObject({
      url: "/api/bff/curriculum/curricula/c1/components",
      body: { subject_id: "s2", level_id: null, workload_hours: "40.5", credits: "2" },
    });
  });

  it("edits and removes components and levels, showing API errors", async () => {
    stubFetch((url) =>
      url.includes("/levels/")
        ? problem(409, "level_in_use", "O nível tem disciplinas.")
        : jsonResponse(detail()),
    );
    render(<CurriculumEditor curriculum={detail()} level="higher" canManage subjects={SUBJECTS} />);
    await userEvent.click(screen.getByRole("button", { name: "Editar Matemática" }));
    expect(screen.getByLabelText("Carga horária (h)")).toHaveValue("60");
    await userEvent.click(screen.getByRole("button", { name: "Salvar" }));
    expect(calls[0]).toMatchObject({ url: "/api/bff/curriculum/components/k1", method: "PUT" });
    await userEvent.click(screen.getByRole("button", { name: "Remover Português" }));
    expect(calls[1]).toMatchObject({ url: "/api/bff/curriculum/components/k2", method: "DELETE" });
    await userEvent.click(screen.getByRole("button", { name: "Excluir 1º período" }));
    expect(await screen.findByText("O nível tem disciplinas.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Editar 1º período" }));
    expect(screen.getByLabelText("Nome")).toHaveValue("1º período");
  });

  it("is read-only for basic active matrices and hides higher-only columns", () => {
    const basic = detail({
      status: "active",
      components: [{ ...detail().components[0]!, credits: null }],
      activation_issues: [],
      levels: [{ id: "l1", sequence: 1, name: "1º ano", reference_age: 6 }],
    });
    render(<CurriculumEditor curriculum={basic} level="basic" canManage subjects={[]} />);
    expect(screen.getByRole("heading", { name: "Séries, anos e disciplinas" })).toBeInTheDocument();
    expect(screen.getByText(/idade de referência 6 anos/)).toBeInTheDocument();
    expect(screen.queryByRole("columnheader", { name: "Créditos" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Adicionar/ })).not.toBeInTheDocument();
  });

  it("guides the empty draft", () => {
    render(
      <CurriculumEditor
        curriculum={detail({ levels: [], components: [] })}
        level="basic"
        canManage
        subjects={SUBJECTS}
      />,
    );
    expect(screen.getByText(/Nenhuma série ou ano cadastrado/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Adicionar disciplina" })).toBeDisabled();
  });
});

describe("curriculum actions", () => {
  it("blocks activation with pending issues and deletes the draft", async () => {
    stubFetch(() => new Response(null, { status: 204 }));
    render(<CurriculumActions curriculum={detail()} />);
    expect(screen.getByRole("button", { name: "Ativar matriz" })).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Excluir rascunho" }));
    await userEvent.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Excluir rascunho" }),
    );
    expect(calls[0]).toMatchObject({ url: "/api/bff/curriculum/curricula/c1", method: "DELETE" });
    expect(routerMock.push).toHaveBeenCalledWith("/app/cursos/pr1");
  });

  it("activates a ready draft and reports failures", async () => {
    stubFetch(() =>
      problem(422, "curriculum_incomplete", "A matriz tem pendências.", {
        non_field_errors: ["Cadastre ao menos um nível."],
      }),
    );
    render(<CurriculumActions curriculum={detail({ activation_issues: [] })} />);
    await userEvent.click(screen.getByRole("button", { name: "Ativar matriz" }));
    await userEvent.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Ativar matriz" }),
    );
    expect(calls[0]).toMatchObject({
      url: "/api/bff/curriculum/curricula/c1/activate",
      method: "POST",
    });
    expect(await screen.findByText(/Cadastre ao menos um nível/)).toBeInTheDocument();
  });

  it("creates a new version from an active matrix and retires it", async () => {
    stubFetch(() => jsonResponse(detail({ id: "c2", version: 2 })));
    render(<CurriculumActions curriculum={detail({ status: "active", activation_issues: [] })} />);
    await userEvent.click(screen.getByRole("button", { name: "Criar nova versão" }));
    await userEvent.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Criar nova versão" }),
    );
    expect(routerMock.push).toHaveBeenCalledWith("/app/matrizes/c2");
    await userEvent.click(screen.getByRole("button", { name: "Descontinuar" }));
    await userEvent.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Descontinuar" }),
    );
    expect(calls[1]).toMatchObject({ url: "/api/bff/curriculum/curricula/c1/retire" });
  });

  it("offers only a new version for retired matrices and edits draft data", async () => {
    stubFetch(() => jsonResponse(detail()));
    const { unmount } = render(<CurriculumActions curriculum={detail({ status: "retired" })} />);
    expect(screen.getAllByRole("button").map((b) => b.textContent)).toEqual(["Criar nova versão"]);
    unmount();
    render(<CurriculumHeaderDialog curriculum={detail()} level="higher" />);
    await userEvent.click(screen.getByRole("button", { name: "Editar dados" }));
    await userEvent.type(screen.getByLabelText(/Mínimo de créditos/), "12");
    await userEvent.click(screen.getByRole("button", { name: "Salvar" }));
    expect(calls[0]).toMatchObject({
      url: "/api/bff/curriculum/curricula/c1",
      body: {
        min_credits_per_period: 12,
        max_credits_per_period: null,
        lesson_duration_minutes: 50,
      },
    });
  });
});
