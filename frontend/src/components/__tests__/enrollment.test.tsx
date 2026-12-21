import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { EnrollmentActions } from "@/components/enrollment/enrollment-actions";
import { EnrollmentForm } from "@/components/enrollment/enrollment-form";
import { enrollmentKind, enrollmentStatus, occupancyLabel } from "@/lib/enrollment";
import { axeViolations, formatViolations } from "@/test/axe";
import { jsonResponse } from "@/test/jwt";
import { routerMock } from "@/test/mocks/next-navigation";

const calls: { url: string; method: string; body: unknown }[] = [];

function stubFetch(handler: (url: string, method: string) => Response) {
  calls.length = 0;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      calls.push({ url, method: init?.method ?? "GET", body: init?.body });
      return handler(url, init?.method ?? "GET");
    }),
  );
}

const problem = (status: number, detail: string, errors = {}) =>
  jsonResponse({ title: "Erro", status, code: "x", detail, errors }, status);

const GROUPS = [
  {
    id: "g1",
    name: "1º A",
    level_name: "1º ano",
    program_name: "Fundamental",
    education_level: "basic",
    status: "open",
    capacity: 25,
    taken: 25,
    available: 0,
  },
  {
    id: "g2",
    name: "1º B",
    level_name: "1º ano",
    program_name: "Fundamental",
    education_level: "basic",
    status: "open",
    capacity: 25,
    taken: 3,
    available: 22,
  },
];
const STUDENTS = [
  {
    id: "s1",
    name: "Lia Souza",
    registration_number: "2026001",
    unit_id: "u1",
    status: "prospect",
    is_complete: true,
  },
  {
    id: "s2",
    name: "Teo Lima",
    registration_number: "2026002",
    unit_id: "u1",
    status: "prospect",
    is_complete: false,
  },
];
const GUARDIANS = [{ person_id: "p1", name: "Rita Souza", relationship: "Mãe", is_default: true }];

function api(url: string, method: string): Response {
  if (url.includes("class-groups")) return jsonResponse(GROUPS);
  if (url.includes("/guardians")) return jsonResponse(GUARDIANS);
  if (url.includes("enrollment/students")) return jsonResponse(STUDENTS);
  if (method === "POST") return jsonResponse({ id: "e1" }, 201);
  return jsonResponse({});
}

const PROPS = {
  units: [
    { id: "u1", name: "Sede" },
    { id: "u2", name: "Norte" },
  ],
  periods: [
    { id: "p1", name: "2026", unit_id: "u1" },
    { id: "p2", name: "2026 Norte", unit_id: "u2" },
  ],
};

beforeEach(() => {
  vi.spyOn(routerMock, "push");
  vi.spyOn(routerMock, "refresh");
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("rótulos", () => {
  it("traduz situação, tipo e ocupação", () => {
    expect(enrollmentStatus("pending")).toEqual({ label: "Pendente", tone: "warning" });
    expect(enrollmentStatus("x")).toEqual({ label: "x", tone: "neutral" });
    expect(enrollmentKind("re_enrollment")).toBe("Rematrícula");
    expect(enrollmentKind("y")).toBe("y");
    expect(occupancyLabel({ capacity: 25, taken: 25, available: 0 }).tone).toBe("danger");
    expect(occupancyLabel({ capacity: 25, taken: 23, available: 2 }).tone).toBe("warning");
    expect(occupancyLabel({ capacity: 25, taken: 3, available: 22 }).label).toBe(
      "22 de 25 vagas livres",
    );
  });
});

describe("EnrollmentForm", () => {
  it("busca aluno, escolhe turma com vaga e registra", async () => {
    stubFetch(api);
    const user = userEvent.setup();
    const { container } = render(<EnrollmentForm {...PROPS} canOverride={false} />);
    expect(await screen.findByText("Lotada (25/25)")).toBeInTheDocument();

    await user.type(screen.getByPlaceholderText("Nome ou RA"), "lia{Enter}");
    expect(await screen.findByText("Lia Souza")).toBeInTheDocument();
    expect(screen.getByText("Cadastro incompleto")).toBeInTheDocument();
    await user.click(screen.getAllByRole("radio", { name: /Lia Souza/ })[0]!);
    await waitFor(() =>
      expect(screen.getByRole("combobox", { name: "Responsável financeiro" })).toHaveValue("p1"),
    );

    await user.click(screen.getByRole("radio", { name: /1º A/ }));
    expect(screen.getByText("Turma lotada")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Registrar matrícula/ })).toBeDisabled();

    await user.click(screen.getByRole("radio", { name: /1º B/ }));
    await user.click(screen.getByRole("button", { name: /Registrar matrícula/ }));
    await waitFor(() => expect(routerMock.push).toHaveBeenCalledWith("/app/matriculas/e1"));
    const post = calls.find((c) => c.method === "POST");
    expect(JSON.parse(String(post?.body))).toMatchObject({
      student_id: "s1",
      class_group_id: "g2",
      financial_guardian_id: "p1",
    });
    expect(formatViolations(await axeViolations(container))).toBe("");
  });

  it("com permissão pede justificativa na turma lotada e mostra erros", async () => {
    stubFetch((url, method) =>
      method === "POST"
        ? problem(422, "Informe a justificativa.", { over_capacity_reason: ["Obrigatório."] })
        : api(url, method),
    );
    const user = userEvent.setup();
    render(<EnrollmentForm {...PROPS} canOverride />);
    await user.click(screen.getByRole("button", { name: "Buscar" }));
    await user.click((await screen.findAllByRole("radio", { name: /Lia Souza/ }))[0]!);
    await user.click(await screen.findByRole("radio", { name: /1º A/ }));
    expect(screen.getByLabelText("Justificativa da vaga excedente")).toBeInTheDocument();
    await waitFor(() =>
      expect(screen.getByRole("combobox", { name: "Responsável financeiro" })).toHaveValue("p1"),
    );
    await user.click(screen.getByRole("button", { name: /Registrar matrícula/ }));
    expect(await screen.findByText("Não foi possível registrar a matrícula")).toBeInTheDocument();
    expect(screen.getByText("Obrigatório.")).toBeInTheDocument();
  });

  it("troca de unidade, sem alunos e sem turmas, e falha de carga", async () => {
    stubFetch((url) => {
      if (url.includes("class-groups"))
        return url.includes("p2") ? jsonResponse([]) : problem(500, "Falhou");
      if (url.includes("enrollment/students")) return jsonResponse([]);
      return jsonResponse({});
    });
    const user = userEvent.setup();
    render(<EnrollmentForm {...PROPS} canOverride={false} />);
    expect(await screen.findByText("Falha ao carregar dados")).toBeInTheDocument();
    await user.selectOptions(screen.getByRole("combobox", { name: "Unidade" }), "u2");
    expect(await screen.findByText("Nenhuma turma aberta neste período.")).toBeInTheDocument();
    await user.selectOptions(screen.getByRole("combobox", { name: "Período letivo" }), "p2");
    await user.click(screen.getByRole("button", { name: "Buscar" }));
    expect(await screen.findByText(/Nenhum aluno encontrado/)).toBeInTheDocument();
    expect(screen.getByText("Escolha o aluno para ver os responsáveis.")).toBeInTheDocument();
  });

  it("aluno sem responsáveis e busca com erro", async () => {
    let fail = false;
    stubFetch((url, method) => {
      if (url.includes("/guardians")) return jsonResponse([]);
      if (url.includes("enrollment/students") && fail) return problem(500, "Erro na busca");
      return api(url, method);
    });
    const user = userEvent.setup();
    render(<EnrollmentForm units={[]} periods={[]} canOverride={false} />);
    expect(screen.getByText("Nenhum período aberto")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Buscar" }));
    await user.click((await screen.findAllByRole("radio", { name: /Lia Souza/ }))[0]!);
    expect(await screen.findByText(/não tem responsável vinculado/)).toBeInTheDocument();
    fail = true;
    await user.click(screen.getByRole("button", { name: "Buscar" }));
    expect(await screen.findByText("Erro na busca")).toBeInTheDocument();
  });
});

describe("EnrollmentActions", () => {
  it("efetiva e cancela com motivo", async () => {
    stubFetch(() => jsonResponse({}));
    const user = userEvent.setup();
    render(<EnrollmentActions id="e1" studentName="Lia Souza" />);

    await user.click(screen.getByRole("button", { name: /Efetivar matrícula/ }));
    expect(screen.getByText(/Lia Souza passa a aluno ativo/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Efetivar" }));
    await waitFor(() => expect(calls[0]?.url).toContain("enrollments/e1/confirm"));

    await user.click(screen.getByRole("button", { name: /Cancelar matrícula/ }));
    const confirm = screen.getAllByRole("button", { name: "Cancelar matrícula" }).at(-1)!;
    expect(confirm).toBeDisabled();
    await user.type(screen.getByLabelText("Motivo"), "Desistência");
    await user.click(confirm);
    await waitFor(() => expect(calls[1]?.body).toContain("Desistência"));
  });

  it("mostra o erro da API no diálogo", async () => {
    stubFetch(() => problem(409, "Só matrículas pendentes podem ser efetivadas."));
    const user = userEvent.setup();
    render(<EnrollmentActions id="e1" studentName="Lia" />);
    await user.click(screen.getByRole("button", { name: /Efetivar matrícula/ }));
    await user.click(screen.getByRole("button", { name: "Efetivar" }));
    expect(
      await screen.findByText("Só matrículas pendentes podem ser efetivadas."),
    ).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Voltar" }));
    expect(screen.queryByRole("alertdialog")).not.toBeInTheDocument();
  });
});
