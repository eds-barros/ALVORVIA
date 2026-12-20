import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  assignmentBody,
  AssignmentDialog,
  ClassGroupActions,
  ClassGroupFormDialog,
  SectionDeleteButton,
  SectionFormDialog,
  SectionStatusButton,
} from "@/components/curriculum/classes";
import { SectionsTable } from "@/components/curriculum/sections-table";
import type { components } from "@/lib/api/schema";
import { formatDate, offerStatus, shiftLabel, teachingRoleLabel } from "@/lib/curriculum";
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

const OPTIONS: S["OfferOptions"] = {
  periods: [
    {
      id: "p1",
      name: "Ano letivo 2027",
      education_level: "basic",
      status: "planned",
      start_date: "2027-02-01",
      end_date: "2027-12-15",
    },
    {
      id: "p2",
      name: "2027.1",
      education_level: "higher",
      status: "planned",
      start_date: "2027-02-01",
      end_date: "2027-06-30",
    },
  ],
  levels: [{ id: "l1", name: "Fundamental — 5º ano (EF1-2027)" }],
  components: [{ id: "c1", name: "ADM101 — Introdução (Administração)" }],
  rooms: [{ id: "r1", name: "S01 — Sala 1 (30 lugares)" }],
  teachers: [
    { id: "t1", name: "Ana Professora" },
    { id: "t2", name: "Bruno Professor" },
  ],
};

const EMPTY: S["OfferOptions"] = { ...OPTIONS, levels: [], components: [], teachers: [] };

const GROUP: S["ClassGroup"] = {
  id: "g1",
  unit_id: "u1",
  academic_period_id: "p1",
  period_name: "Ano letivo 2027",
  level_id: "l1",
  level_name: "5º ano",
  curriculum_id: "cu1",
  program_name: "Fundamental",
  name: "5º A",
  shift: "morning",
  capacity: 25,
  default_room_id: "r1",
  status: "planned",
  sections_total: 2,
};

const ASSIGNMENT: S["TeachingAssignment"] = {
  id: "a1",
  section_id: "sec1",
  teacher_id: "t1",
  teacher_name: "Ana Professora",
  role: "lead",
  valid_from: "2027-02-01",
  valid_until: null,
  weekly_hours: "4.00",
};

function section(overrides: Partial<S["Section"]> = {}): S["Section"] {
  return {
    id: "sec1",
    unit_id: "u1",
    academic_period_id: "p1",
    period_name: "Ano letivo 2027",
    component_id: "c1",
    subject_code: "MAT",
    subject_name: "Matemática",
    class_group_id: "g1",
    class_group_name: "5º A",
    code: "5A-MAT",
    capacity: null,
    effective_capacity: 25,
    shift: "morning",
    room_id: null,
    room_code: "S01",
    status: "planned",
    assignments: [ASSIGNMENT],
    ...overrides,
  };
}

describe("class labels", () => {
  it("maps shifts, roles, status and dates", () => {
    expect(shiftLabel("evening")).toBe("Noite");
    expect(shiftLabel("x")).toBe("x");
    expect(teachingRoleLabel("substitute")).toBe("Substituto");
    expect(offerStatus("cancelled")).toEqual({ label: "Cancelada", tone: "danger" });
    expect(offerStatus("x")).toEqual({ label: "x", tone: "neutral" });
    expect(formatDate("2027-03-01")).toBe("01/03/2027");
    expect(formatDate(null)).toBe("em aberto");
  });

  it("builds the assignment body with optional fields", () => {
    const data = new FormData();
    data.set("teacher_id", "t1");
    data.set("weekly_hours", "4,5");
    expect(assignmentBody(data)).toEqual({
      teacher_id: "t1",
      role: "lead",
      valid_from: null,
      valid_until: null,
      weekly_hours: "4.5",
    });
  });
});

describe("class group forms", () => {
  it("creates a class group and opens it", async () => {
    stubFetch(() => jsonResponse({ ...GROUP, id: "new", sections: [] }, 201));
    const { container } = render(<ClassGroupFormDialog unitId="u1" options={OPTIONS} />);
    await userEvent.click(screen.getByRole("button", { name: "Nova turma" }));
    expect(formatViolations(await axeViolations(container.ownerDocument.body))).toBe("");
    const period = screen.getByLabelText("Período letivo");
    expect(within(period).queryByText("2027.1")).not.toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("Nome"), "5º A");
    await userEvent.click(screen.getByRole("button", { name: "Criar turma" }));
    expect(calls[0]).toMatchObject({
      url: "/api/bff/curriculum/class-groups",
      method: "POST",
      body: {
        unit_id: "u1",
        academic_period_id: "p1",
        level_id: "l1",
        name: "5º A",
        shift: "morning",
        capacity: 30,
        default_room_id: null,
      },
    });
    expect(routerMock.push).toHaveBeenCalledWith("/app/turmas/new");
  });

  it("disables creation without levels and edits with field errors", async () => {
    const { unmount } = render(<ClassGroupFormDialog unitId="u1" options={EMPTY} />);
    expect(screen.getByRole("button", { name: "Nova turma" })).toBeDisabled();
    unmount();
    stubFetch(() =>
      problem(422, "capacity_exceeds_room", "Erro", { capacity: ["Excede a sala."] }),
    );
    render(<ClassGroupFormDialog unitId="u1" options={OPTIONS} initial={GROUP} />);
    await userEvent.click(screen.getByRole("button", { name: "Editar turma" }));
    expect(screen.queryByLabelText("Série ou ano")).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Salvar" }));
    expect(calls[0]).toMatchObject({
      url: "/api/bff/curriculum/class-groups/g1",
      method: "PUT",
      body: { name: "5º A", shift: "morning", capacity: 25, default_room_id: "r1" },
    });
    expect(await screen.findByText("Excede a sala.")).toBeInTheDocument();
  });

  it("opens, reverts and closes a class group", async () => {
    stubFetch(() => jsonResponse({}));
    const { unmount } = render(<ClassGroupActions group={GROUP} />);
    await userEvent.click(screen.getByRole("button", { name: "Abrir turma" }));
    await userEvent.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Abrir turma" }),
    );
    expect(calls[0]).toMatchObject({
      url: "/api/bff/curriculum/class-groups/g1/status",
      body: { status: "open" },
    });
    unmount();
    stubFetch(() => problem(409, "x", "Turma com matrículas."));
    render(<ClassGroupActions group={{ ...GROUP, status: "open" }} />);
    expect(screen.queryByRole("button", { name: "Excluir turma" })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Encerrar turma" }));
    await userEvent.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Encerrar turma" }),
    );
    expect(await screen.findByText("Turma com matrículas.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Cancelar" }));
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
  });

  it("deletes a planned class group and returns to the list", async () => {
    stubFetch(() => new Response(null, { status: 204 }));
    render(<ClassGroupActions group={GROUP} />);
    await userEvent.click(screen.getByRole("button", { name: "Excluir turma" }));
    await userEvent.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Excluir" }),
    );
    expect(calls[0]).toMatchObject({
      url: "/api/bff/curriculum/class-groups/g1",
      method: "DELETE",
    });
    expect(routerMock.push).toHaveBeenCalledWith("/app/turmas");
  });

  it("keeps the delete dialog open on error", async () => {
    stubFetch(() => problem(409, "x", "Não pode excluir."));
    render(<ClassGroupActions group={GROUP} />);
    await userEvent.click(screen.getByRole("button", { name: "Excluir turma" }));
    await userEvent.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Excluir" }),
    );
    expect(await screen.findByText("Não pode excluir.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Cancelar" }));
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
  });
});

describe("section forms", () => {
  it("creates a higher education offer", async () => {
    stubFetch(() => jsonResponse(section({ class_group_id: null }), 201));
    render(<SectionFormDialog unitId="u2" options={OPTIONS} />);
    await userEvent.click(screen.getByRole("button", { name: "Nova oferta" }));
    await userEvent.type(screen.getByLabelText("Código"), "ADM101-T01");
    await userEvent.selectOptions(screen.getByLabelText(/Sala/), "r1");
    await userEvent.click(screen.getByRole("button", { name: "Criar oferta" }));
    expect(calls[0]).toMatchObject({
      url: "/api/bff/curriculum/sections",
      method: "POST",
      body: {
        unit_id: "u2",
        academic_period_id: "p2",
        component_id: "c1",
        code: "ADM101-T01",
        capacity: 50,
        shift: "evening",
        room_id: "r1",
      },
    });
  });

  it("edits a school section without room and with optional capacity", async () => {
    render(<SectionFormDialog unitId="u1" options={EMPTY} />);
    expect(screen.getByRole("button", { name: "Nova oferta" })).toBeDisabled();
    stubFetch(() => jsonResponse(section()));
    render(<SectionFormDialog unitId="u1" options={OPTIONS} initial={section()} />);
    await userEvent.click(screen.getByRole("button", { name: "Editar 5A-MAT" }));
    expect(screen.queryByLabelText(/Sala/)).not.toBeInTheDocument();
    expect(screen.getByLabelText(/Vagas/)).toHaveValue(null);
    await userEvent.click(screen.getByRole("button", { name: "Salvar" }));
    expect(calls[0]).toMatchObject({
      url: "/api/bff/curriculum/sections/sec1",
      method: "PUT",
      body: { code: "5A-MAT", shift: "morning", capacity: null, room_id: null },
    });
  });

  it.each([
    [{ class_group_id: "g1", status: "planned" }, "Cancelar oferta", "cancelled"],
    [{ class_group_id: null, status: "planned" }, "Abrir", "open"],
    [{ class_group_id: null, status: "open" }, "Encerrar", "closed"],
  ] as const)("changes section status %#", async (overrides, label, status) => {
    stubFetch(() => jsonResponse(section()));
    render(<SectionStatusButton section={section(overrides)} />);
    await userEvent.click(screen.getByRole("button", { name: label }));
    await userEvent.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: label }),
    );
    expect(calls[0]).toMatchObject({
      url: "/api/bff/curriculum/sections/sec1/status",
      body: { status },
    });
  });

  it("shows status errors and hides final states", async () => {
    stubFetch(() => problem(409, "x", "Há matrículas."));
    render(<SectionStatusButton section={section()} />);
    await userEvent.click(screen.getByRole("button", { name: "Cancelar oferta" }));
    await userEvent.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Cancelar oferta" }),
    );
    expect(await screen.findByText("Há matrículas.")).toBeInTheDocument();
    const { container } = render(
      <>
        <SectionStatusButton section={section({ status: "cancelled" })} />
        <SectionStatusButton section={section({ class_group_id: null, status: "closed" })} />
        <SectionDeleteButton section={section()} />
      </>,
    );
    expect(container).toBeEmptyDOMElement();
  });
});

describe("teacher assignments", () => {
  it("assigns a teacher with dates and hours", async () => {
    stubFetch(() => jsonResponse(section(), 201));
    render(<AssignmentDialog section={section()} teachers={OPTIONS.teachers} />);
    await userEvent.click(screen.getByRole("button", { name: "Alocar professor em 5A-MAT" }));
    await userEvent.selectOptions(screen.getByLabelText("Professor"), "t2");
    await userEvent.selectOptions(screen.getByLabelText("Papel"), "substitute");
    await userEvent.type(screen.getByLabelText(/Início/), "2027-03-01");
    await userEvent.type(screen.getByLabelText(/Horas semanais/), "4");
    await userEvent.click(screen.getByRole("button", { name: "Alocar" }));
    expect(calls[0]).toMatchObject({
      url: "/api/bff/curriculum/sections/sec1/assignments",
      method: "POST",
      body: { teacher_id: "t2", role: "substitute", valid_from: "2027-03-01", weekly_hours: "4" },
    });
  });

  it("edits an assignment and shows conflicts", async () => {
    stubFetch(() => problem(409, "lead_overlap", "Já há professor titular no intervalo."));
    render(
      <AssignmentDialog section={section()} teachers={OPTIONS.teachers} initial={ASSIGNMENT} />,
    );
    await userEvent.click(
      screen.getByRole("button", { name: "Editar alocação de Ana Professora" }),
    );
    await userEvent.click(screen.getByRole("button", { name: "Salvar" }));
    expect(calls[0]).toMatchObject({ url: "/api/bff/curriculum/assignments/a1", method: "PUT" });
    expect(await screen.findByText("Já há professor titular no intervalo.")).toBeInTheDocument();
  });
});

describe("sections table", () => {
  it("lists sections with teachers and management actions", async () => {
    const { container } = render(
      <SectionsTable
        sections={[
          section(),
          section({
            id: "sec2",
            code: "5A-POR",
            subject_name: "Português",
            room_code: null,
            assignments: [],
            status: "closed",
          }),
          section({ id: "sec3", code: "ADM-T1", class_group_id: null, assignments: [] }),
        ]}
        caption="Turmas-disciplina"
        options={OPTIONS}
        unitId="u1"
      />,
    );
    expect(formatViolations(await axeViolations(container))).toBe("");
    const rows = screen.getAllByRole("row");
    expect(within(rows[1]!).getByText("Ana Professora")).toBeInTheDocument();
    expect(within(rows[1]!).getByText(/Titular · 01\/02\/2027 a em aberto/)).toBeInTheDocument();
    expect(within(rows[2]!).getByText("Sem professor")).toBeInTheDocument();
    expect(within(rows[2]!).getByText("—")).toBeInTheDocument();
    expect(
      within(rows[2]!).queryByRole("button", { name: /Alocar professor/ }),
    ).not.toBeInTheDocument();
    expect(within(rows[3]!).getByRole("button", { name: "Excluir ADM-T1" })).toBeInTheDocument();
  });

  it("is read-only without options", () => {
    render(<SectionsTable sections={[section()]} caption="Ofertas" options={null} unitId="u1" />);
    expect(screen.queryByRole("columnheader", { name: "Ações" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });
});
