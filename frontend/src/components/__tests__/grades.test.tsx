import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { GradesScreen } from "@/components/academic/grades";
import { SchemeForm, type SavedScheme } from "@/components/academic/scheme-form";
import {
  closureStatus,
  formatGrade,
  gradeText,
  optionLabel,
  parseGrade,
  SCHEME_KINDS,
  type GradeSheet,
} from "@/lib/academic";
import { buildDashboard } from "@/lib/dashboard";
import { axeViolations, formatViolations } from "@/test/axe";
import { jsonResponse } from "@/test/jwt";
import { routerMock } from "@/test/mocks/next-navigation";

const calls: { url: string; method: string; body: string }[] = [];
let respond: (method: string, url: string) => Response;
beforeEach(() => {
  calls.length = 0;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      const method = init?.method ?? "GET";
      calls.push({ url, method, body: String(init?.body ?? "") });
      return respond(method, url);
    }),
  );
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const stage = (id: string, name: string): GradeSheet["stage"] => ({
  id,
  sequence: id === "st1" ? 1 : 2,
  name,
  start_date: "2027-02-01",
  end_date: "2027-04-30",
  entry_deadline: "2027-05-05",
  is_closed: false,
});
const row = (id: string, name: string, over: Partial<GradeSheet["rows"][number]> = {}) => ({
  section_enrollment_id: id,
  student_name: name,
  registration_number: "1",
  is_current: true,
  scores: [],
  absent_hours: "2.00",
  average: null,
  final_average: null,
  is_below: false,
  concept: "",
  report: "",
  has_report: false,
  ...over,
});
const base: GradeSheet = {
  section: {
    id: "s1",
    code: "5A-MAT",
    subject_name: "Matemática",
    class_group_name: "5º A",
    shift_label: "Manhã",
    unit_name: "Sede",
    period_name: "2027",
    teacher_names: ["Rui Prado"],
    students_total: 2,
    lessons_total: 1,
    lessons_pending: 0,
    last_lesson_date: null,
  },
  stages: [stage("st1", "1ª etapa"), stage("st2", "2ª etapa")],
  stage: stage("st1", "1ª etapa"),
  status: "open",
  scheme: {
    name: "Fundamental",
    kind: "numeric",
    max_value: "10.00",
    passing_grade: "6.00",
    stage_formula: "weighted",
    recovery_policy: "replace_if_higher",
    concepts: [],
  },
  is_graded: true,
  has_final_recovery: false,
  assessments: [
    {
      id: "p",
      name: "Prova",
      kind: "regular",
      weight: "3.00",
      max_score: "10.00",
      date: null,
    },
    {
      id: "t",
      name: "Trabalho",
      kind: "regular",
      weight: "1.00",
      max_score: "5.00",
      date: null,
    },
  ],
  rows: [
    row("a", "Ana Lima", {
      scores: [{ assessment_id: "p", value: "4.50", is_exempt: false }],
      average: "4.50",
      final_average: "4.50",
      is_below: true,
    }),
    row("b", "Beto Reis", {
      scores: [{ assessment_id: "p", value: null, is_exempt: true }],
      is_current: false,
    }),
  ],
  pending: [],
  can_edit: true,
  needs_reason: false,
  can_reopen: false,
  locked_reason: "",
};
const show = (over: Partial<GradeSheet> = {}) =>
  render(
    <GradesScreen
      initial={{ ...base, ...over }}
      base="/app/professor/turmas/s1"
      list={{ label: "Minhas turmas", href: "/app/professor/turmas" }}
    />,
  );
const click = (name: string | RegExp) => userEvent.click(screen.getByRole("button", { name }));
const cell = (name: string) => screen.getByRole("textbox", { name });

describe("notas: leitura e rótulos", () => {
  it("lê e escreve a célula", () => {
    expect(parseGrade("7,5", "10")).toEqual({ value: "7.5", is_exempt: false });
    expect(parseGrade("d", "10")).toEqual({ value: null, is_exempt: true });
    expect(parseGrade(" ", "10")).toEqual({ value: null, is_exempt: false });
    for (const bad of ["11", "-1", "7,555", "x"]) expect(parseGrade(bad, "10")).toBeNull();
    expect(gradeText()).toBe("");
    expect(gradeText({ value: null, is_exempt: true })).toBe("D");
    expect(gradeText({ value: null, is_exempt: false })).toBe("");
    expect(formatGrade(null)).toBe("—");
    expect(closureStatus("x").label).toBe("x");
    expect(optionLabel(SCHEME_KINDS, "x")).toBe("x");
  });

  it("leva o fechamento atrasado ao painel", () => {
    const { actions } = buildDashboard({
      today: "2027-05-10",
      academic: {
        lessons_pending: 0,
        students_flagged: 0,
        closings_overdue: 1,
        results_to_compute: 0,
        results_to_publish: 0,
      },
    });
    expect(actions[0]!.title).toBe("1 diário com fechamento atrasado");
  });
});

describe("grade de notas", () => {
  it("salva só as células alteradas e mostra a média devolvida", async () => {
    respond = () =>
      jsonResponse({
        ...base,
        rows: [{ ...base.rows[0]!, final_average: "7.80", is_below: false }],
      });
    const { container } = show();
    expect(screen.getByText("abaixo da média")).toBeInTheDocument();
    expect(cell("Prova de Beto Reis")).toHaveValue("D");
    const violations = await axeViolations(container);
    expect(violations, formatViolations(violations)).toEqual([]);

    await userEvent.type(cell("Trabalho de Ana Lima"), "4,5{Enter}");
    expect(cell("Trabalho de Beto Reis")).toHaveFocus();
    await userEvent.type(cell("Trabalho de Beto Reis"), "d");
    expect(screen.getByRole("button", { name: "Fechar etapa" })).toBeDisabled();
    await click("Salvar");
    expect(await screen.findByText("Lançamentos salvos.")).toBeInTheDocument();
    expect(calls[0]).toMatchObject({ method: "PUT" });
    expect(JSON.parse(calls[0]!.body)).toEqual({
      stage_id: "st1",
      scores: [
        { assessment_id: "t", section_enrollment_id: "a", value: "4.5", is_exempt: false },
        { assessment_id: "t", section_enrollment_id: "b", value: null, is_exempt: true },
      ],
      records: [],
      reason: "",
    });
    expect(screen.getByText("7,8")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Salvar" })).not.toBeInTheDocument();
  });

  it("recusa nota acima do valor e não deixa trocar de etapa sem salvar", async () => {
    show();
    await userEvent.type(cell("Trabalho de Ana Lima"), "6");
    expect(cell("Trabalho de Ana Lima")).toBeInvalid();
    expect(screen.getByRole("button", { name: "Salvar" })).toBeDisabled();
    await userEvent.click(screen.getByRole("link", { name: "2ª etapa" }));
    expect(screen.getByText(/Salve ou descarte/)).toBeInTheDocument();
    await click("Descartar");
    expect(cell("Trabalho de Ana Lima")).toHaveValue("");
    expect(screen.queryByText(/Salve ou descarte/)).not.toBeInTheDocument();
  });

  it("pede justificativa à Direção e mostra o erro da API", async () => {
    respond = () => jsonResponse({ code: "x", detail: "Prazo encerrado.", errors: {} }, 409);
    show({ needs_reason: true });
    await userEvent.type(cell("Trabalho de Ana Lima"), "5");
    expect(screen.getByRole("button", { name: "Salvar" })).toBeDisabled();
    await userEvent.type(screen.getByLabelText("Justificativa da correção"), "Erro");
    await click("Salvar");
    expect(await screen.findByText("Prazo encerrado.")).toBeInTheDocument();
    expect(cell("Trabalho de Ana Lima")).toHaveValue("5");
  });

  it("cria, altera e exclui avaliações", async () => {
    const recovery = { ...base.assessments[0]!, id: "r", name: "Recuperação", kind: "recovery" };
    respond = (method) =>
      method === "DELETE"
        ? new Response(null, { status: 204 })
        : method === "GET"
          ? jsonResponse({ ...base, assessments: [base.assessments[0]] })
          : jsonResponse({ ...base, assessments: [...base.assessments, recovery] });
    show();
    await click("Nova avaliação");
    const dialog = within(screen.getByRole("dialog"));
    await userEvent.type(dialog.getByLabelText("Nome"), "Seminário");
    await userEvent.clear(dialog.getByLabelText("Peso"));
    await userEvent.type(dialog.getByLabelText("Peso"), "1,5");
    await userEvent.click(dialog.getByRole("button", { name: "Salvar" }));
    expect(await screen.findByText("Avaliações atualizadas.")).toBeInTheDocument();
    expect(JSON.parse(calls[0]!.body)).toMatchObject({
      stage_id: "st1",
      name: "Seminário",
      kind: "regular",
      weight: "1.5",
      max_score: "10",
      date: null,
    });
    expect(screen.queryByRole("button", { name: "Recuperação" })).not.toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "Média" })).toBeInTheDocument();

    await userEvent.type(cell("Trabalho de Ana Lima"), "5");
    await click("Editar Trabalho");
    await click("Excluir");
    await click("Excluir avaliação e notas");
    await waitFor(() => expect(calls.at(-1)!.method).toBe("GET"));
    await waitFor(() =>
      expect(screen.queryByRole("button", { name: "Editar Trabalho" })).not.toBeInTheDocument(),
    );
    expect(screen.queryByText(/por salvar/)).not.toBeInTheDocument();
  });

  it("cria a recuperação só com a data e mostra o erro no diálogo", async () => {
    respond = () =>
      jsonResponse({ code: "x", detail: "Fora da etapa.", errors: { date: ["Data fora."] } }, 422);
    show();
    await click("Recuperação");
    expect(screen.queryByLabelText("Nome")).not.toBeInTheDocument();
    await click("Salvar");
    expect(await screen.findByText("Data fora.")).toBeInTheDocument();
    expect(JSON.parse(calls[0]!.body)).toMatchObject({ kind: "recovery" });
    await click("Voltar");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });
});

describe("fechamento", () => {
  it("lista o que falta e bloqueia o fechamento", () => {
    show({ pending: ["2 nota(s) por lançar."], assessments: [] });
    expect(screen.getByText("2 nota(s) por lançar.")).toBeInTheDocument();
    expect(screen.getByText("Nenhuma avaliação na etapa")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Fechar etapa" })).toBeDisabled();
  });

  it("fecha com confirmação", async () => {
    respond = () => jsonResponse({ ...base, status: "closed", can_edit: false });
    show();
    await click("Fechar etapa");
    const dialog = within(screen.getByRole("alertdialog"));
    expect(dialog.getByText(/1 abaixo do esperado/)).toBeInTheDocument();
    await userEvent.click(dialog.getByRole("button", { name: "Fechar etapa" }));
    expect(await screen.findByText("Fechado")).toBeInTheDocument();
    expect(calls[0]!.url).toContain("academic/sections/s1/closing");
    expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  });

  it("reabre só com justificativa", async () => {
    respond = () => jsonResponse({ ...base, status: "reopened" });
    show({
      status: "closed",
      can_edit: false,
      can_reopen: true,
      locked_reason: "O diário está fechado.",
    });
    expect(screen.getByText("O diário está fechado.")).toBeInTheDocument();
    await click("Reabrir etapa");
    const dialog = within(screen.getByRole("alertdialog"));
    expect(dialog.getByRole("button", { name: "Reabrir etapa" })).toBeDisabled();
    await userEvent.type(dialog.getByLabelText("Justificativa da reabertura"), "Nota trocada");
    await userEvent.click(dialog.getByRole("button", { name: "Reabrir etapa" }));
    expect(await screen.findByText("Reaberto")).toBeInTheDocument();
    expect(JSON.parse(calls[0]!.body)).toEqual({ stage_id: "st1", reason: "Nota trocada" });
  });

  it("explica a disciplina sem avaliação, sem sistema e sem alunos", () => {
    const { unmount } = show({ is_graded: false, scheme: null });
    expect(screen.getByText("Disciplina sem avaliação")).toBeInTheDocument();
    unmount();
    const second = show({ scheme: null, pending: ["Nenhum sistema de avaliação vale."] });
    expect(screen.queryByRole("button", { name: "Nova avaliação" })).not.toBeInTheDocument();
    second.unmount();
    show({ rows: [] });
    expect(screen.getByText("Nenhum aluno na etapa")).toBeInTheDocument();
  });
});

describe("conceito e parecer", () => {
  const concept: GradeSheet["scheme"] = {
    ...base.scheme!,
    kind: "concept",
    concepts: [
      { code: "A", label: "Atingiu", is_passing: true },
      { code: "N", label: "", is_passing: false },
    ],
  };

  it("lança o conceito e a observação do aluno", async () => {
    respond = () => jsonResponse({ ...base, scheme: concept });
    const { container } = show({ scheme: concept });
    expect(screen.getByText("Abaixo do esperado")).toBeInTheDocument();
    await userEvent.selectOptions(
      screen.getByRole("combobox", { name: "Conceito de Ana Lima" }),
      "A",
    );
    await userEvent.type(screen.getByRole("textbox", { name: "Observação de Ana Lima" }), "Bem");
    const violations = await axeViolations(container);
    expect(violations, formatViolations(violations)).toEqual([]);
    await click("Salvar");
    await waitFor(() => expect(calls).toHaveLength(1));
    expect(JSON.parse(calls[0]!.body).records).toEqual([
      { section_enrollment_id: "a", concept: "A", report: "Bem" },
    ]);
  });

  it("não mostra o texto do parecer a quem só consulta", () => {
    show({
      can_edit: false,
      scheme: { ...base.scheme!, kind: "descriptive" },
      rows: [
        row("a", "Ana Lima", { has_report: true }),
        row("b", "Beto Reis"),
        row("c", "Caio Sá", { report: "Avançou.", has_report: true }),
      ],
    });
    expect(screen.getByText(/aparece só para o professor/)).toBeInTheDocument();
    expect(screen.getByText("Sem parecer")).toBeInTheDocument();
    expect(screen.getByText("Avançou.")).toBeInTheDocument();
  });
});

describe("sistema de avaliação", () => {
  const options = [{ id: "c1", label: "Fundamental 2027", levels: [{ id: "l5", name: "5º ano" }] }];
  const saved: SavedScheme = {
    id: "g1",
    name: "Fundamental",
    kind: "numeric",
    max_value: "10.00",
    decimal_places: 1,
    rounding: "half_up",
    passing_grade: "6.00",
    final_passing_grade: "6.00",
    stage_formula: "weighted",
    final_formula: "weighted",
    recovery_policy: "none",
    is_active: true,
    weights: [
      { sequence: 1, weight: "1.00" },
      { sequence: 2, weight: "2.00" },
    ],
    concepts: [],
    assignments: [{ curriculum_id: "c1", level_id: null }],
    is_used: true,
    is_final_locked: false,
    final_recovery_policy: "none",
    final_recovery_passing_grade: "6.00",
  };

  it("simula e cria com as séries escolhidas", async () => {
    const push = vi.spyOn(routerMock, "push");
    respond = (_, url) =>
      url.includes("simulate")
        ? jsonResponse({
            stages: [{ result: "7.00", is_passing: true }],
            year_average: "6.50",
            is_passing: true,
          })
        : jsonResponse({ id: "g1" }, 201);
    const { container } = render(<SchemeForm options={options} />);
    const violations = await axeViolations(container);
    expect(violations, formatViolations(violations)).toEqual([]);
    await userEvent.type(screen.getByLabelText("Nome"), "Fundamental");
    await userEvent.type(screen.getByLabelText("Recuperação da 2ª etapa"), "6,5");
    await userEvent.clear(screen.getByLabelText("Média da 4ª etapa"));
    await click("Simular");
    expect(await screen.findByText("Ano: 6,5")).toBeInTheDocument();
    const sent = JSON.parse(calls[0]!.body);
    expect(sent.stages).toHaveLength(3);
    expect(sent.stages[1]).toEqual({ average: "5", recovery: "6.5" });
    // Mudou a regra: o resultado antigo some.
    await userEvent.selectOptions(screen.getByLabelText("Arredondamento"), "half_step");
    expect(screen.queryByText("Ano: 6,5")).not.toBeInTheDocument();

    await userEvent.click(screen.getByRole("checkbox", { name: "Fundamental 2027: 5º ano" }));
    await click("Salvar");
    await waitFor(() => expect(push).toHaveBeenCalledWith("/app/academico/avaliacao"));
    expect(JSON.parse(calls[1]!.body)).toMatchObject({
      name: "Fundamental",
      kind: "numeric",
      rounding: "half_step",
      weights: [],
      concepts: [],
      assignments: [{ curriculum_id: "c1", level_id: "l5" }],
    });
  });

  it("monta a escala de conceitos e mostra o erro do campo", async () => {
    respond = () =>
      jsonResponse(
        {
          code: "x",
          detail: "Revise.",
          errors: { concepts: ["Informe ao menos dois conceitos."] },
        },
        422,
      );
    render(<SchemeForm options={[]} />);
    await userEvent.selectOptions(screen.getByLabelText("Tipo de avaliação"), "concept");
    await click("Conceito");
    await userEvent.type(screen.getAllByLabelText("Conceito")[2]!, "C");
    await userEvent.type(screen.getAllByLabelText(/Significado/)[2]!, "Em processo");
    await click("Remover o conceito 1");
    await click("Salvar");
    expect(await screen.findByText("Informe ao menos dois conceitos.")).toBeInTheDocument();
    expect(JSON.parse(calls[0]!.body).concepts).toEqual([
      { code: "", label: "", is_passing: false },
      { code: "C", label: "Em processo", is_passing: false },
    ]);
  });

  it("trava as regras quando há diário fechado", async () => {
    respond = () => jsonResponse(saved);
    render(<SchemeForm scheme={saved} options={options} />);
    expect(screen.getByLabelText("Nota máxima")).toBeDisabled();
    expect(screen.getByLabelText("Peso da 2ª")).toHaveValue("2");
    expect(screen.queryByRole("button", { name: "Excluir" })).not.toBeInTheDocument();
    await click("Salvar");
    await waitFor(() => expect(calls[0]!.method).toBe("PUT"));
    expect(JSON.parse(calls[0]!.body).weights).toEqual([
      { sequence: 1, weight: "1" },
      { sequence: 2, weight: "2" },
    ]);
  });

  it("exclui um sistema sem uso e ajusta os pesos das etapas", async () => {
    const push = vi.spyOn(routerMock, "push");
    respond = () => new Response(null, { status: 204 });
    render(<SchemeForm scheme={{ ...saved, is_used: false }} options={options} />);
    await click("Mais uma etapa");
    expect(screen.getByLabelText("Peso da 3ª")).toHaveValue("1");
    await click("Tirar a última");
    expect(screen.queryByLabelText("Peso da 3ª")).not.toBeInTheDocument();
    await click("Excluir");
    await userEvent.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Excluir" }),
    );
    await waitFor(() => expect(push).toHaveBeenCalled());
    expect(calls[0]!.method).toBe("DELETE");
  });
});
