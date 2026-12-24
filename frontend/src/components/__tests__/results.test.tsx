import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ClassResultScreen } from "@/components/academic/class-result";
import { CouncilForm } from "@/components/academic/council-form";
import { ExamSheetScreen } from "@/components/academic/exam-sheet";
import { PortalReportCard } from "@/components/academic/portal-report-card";
import { TranscriptScreen } from "@/components/academic/transcript";
import {
  formatFinal,
  resultStatus,
  type ClassResult,
  type ExamSheet,
  type ReportCard,
  type StudentResult,
  type Transcript,
} from "@/lib/academic";
import { buildDashboard } from "@/lib/dashboard";
import { axeViolations, formatViolations } from "@/test/axe";
import { jsonResponse } from "@/test/jwt";
import { routerMock } from "@/test/mocks/next-navigation";

const calls: { url: string; method: string; body: string }[] = [];
let respond: (method: string, url: string) => Response;
const open = vi.fn();
beforeEach(() => {
  calls.length = 0;
  open.mockReset();
  vi.stubGlobal("open", open);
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

const problem = (detail: string) =>
  jsonResponse({ type: "about:blank", title: "x", status: 409, code: "x", detail }, 409);
const stage = (id: string, name: string, sequence: number): ClassResult["stages"][number] => ({
  id,
  sequence,
  name,
  start_date: "2027-02-01",
  end_date: "2027-06-30",
  entry_deadline: "2027-07-05",
  is_closed: false,
});
const STAGES = [stage("s1", "1º semestre", 1), stage("s2", "2º semestre", 2)];

const student = (id: string, name: string, over: Partial<StudentResult> = {}): StudentResult => ({
  enrollment_id: id,
  student_id: `p-${id}`,
  student_name: name,
  registration_number: "2027001",
  status: "failed_grade",
  base_status: "failed_grade",
  can_deliberate: true,
  attendance_pct: "92.50",
  min_attendance_pct: "75.00",
  absent_hours: "4.00",
  subjects: [
    {
      subject_name: "Matemática",
      year_average: "4.50",
      exam_score: "4.80",
      final_average: "4.80",
      concept: "",
      stages_count: 1,
      status: "failed_grade",
    },
    {
      subject_name: "Arte",
      year_average: null,
      exam_score: null,
      final_average: null,
      concept: "A",
      stages_count: 2,
      status: "approved",
    },
  ],
  ...over,
});
const result = (over: Partial<ClassResult> = {}): ClassResult => ({
  class_group_id: "g1",
  class_group_name: "5º A",
  level_name: "5º ano",
  period_name: "2027",
  status: "computed",
  computed_at: "2027-12-10T12:00:00Z",
  published_at: null,
  stages: STAGES,
  pending: [],
  students: [student("e1", "Lia Souza")],
  council: null,
  has_council: false,
  can_manage: true,
  can_council: true,
  can_reopen: false,
  ...over,
});

describe("resultado da turma", () => {
  it("apura, explica cada disciplina e publica com confirmação", async () => {
    respond = (_, url) =>
      jsonResponse(url.endsWith("publish") ? result({ status: "published" }) : result());
    const user = userEvent.setup();
    const { container } = render(
      <ClassResultScreen initial={result({ status: "open", students: [], computed_at: null })} />,
    );
    expect(screen.getByText("Resultado ainda não apurado")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Apurar resultado" }));
    expect(await screen.findByText("Resultado apurado.")).toBeInTheDocument();
    expect(
      screen.getByText(/Média 4,5 · recuperação 4,8 · nota final 4,8 · 1 de 2 etapas/),
    ).toBeInTheDocument();
    expect(screen.getByText(/Conceito A/)).toBeInTheDocument();
    expect(formatViolations(await axeViolations(container))).toBe("");

    await user.click(screen.getByRole("button", { name: "Publicar" }));
    const dialog = screen.getByRole("alertdialog");
    expect(dialog).toHaveTextContent("só a Direção reabre");
    await user.click(within(dialog).getByRole("button", { name: "Publicar" }));
    expect(await screen.findByText(/As famílias foram avisadas/)).toBeInTheDocument();
    expect(calls.map((c) => c.url)).toEqual([
      "/api/bff/academic/results/g1/compute",
      "/api/bff/academic/results/g1/publish",
    ]);
    expect(screen.queryByRole("button", { name: /Apurar/ })).not.toBeInTheDocument();
  });

  it("não publica com aluno em recuperação e mostra as pendências", () => {
    const { rerender } = render(
      <ClassResultScreen
        initial={result({ students: [student("e1", "Lia", { status: "in_recovery" })] })}
      />,
    );
    expect(screen.getByRole("button", { name: "Publicar" })).toBeDisabled();
    expect(screen.getByText("1 aluno(s) sem situação definida")).toBeInTheDocument();
    rerender(
      <ClassResultScreen
        key="2"
        initial={result({ status: "open", pending: ["Matemática: falta fechar 1º semestre."] })}
      />,
    );
    expect(screen.getByRole("button", { name: "Apurar resultado" })).toBeDisabled();
    expect(screen.getByText("Matemática: falta fechar 1º semestre.")).toBeInTheDocument();
  });

  it("reabre com justificativa, abre a ata e baixa os boletins", async () => {
    const user = userEvent.setup();
    vi.stubGlobal(
      "URL",
      Object.assign(URL, { createObjectURL: () => "blob:x", revokeObjectURL: vi.fn() }),
    );
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    respond = (_, url) => {
      if (url.includes("report-card")) return new Response("%PDF", { status: 200 });
      if (url.endsWith("document"))
        return jsonResponse({ url: "https://files.test/a", expires_in: 60, filename: "a.pdf" });
      return problem("Período encerrado.");
    };
    render(
      <ClassResultScreen
        initial={result({
          status: "published",
          published_at: "2027-12-12T12:00:00Z",
          can_reopen: true,
          students: [student("e1", "Lia", { status: "approved_by_council" })],
          council: {
            held_on: "2027-12-11",
            participants: "x",
            notes: "",
            decisions: [],
            has_document: true,
          },
        })}
      />,
    );
    expect(screen.getByText("Apurado: reprovado por nota")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Ata do conselho" }));
    await waitFor(() => expect(open).toHaveBeenCalled());
    await user.selectOptions(screen.getByLabelText("Boletim"), "s1");
    await user.click(screen.getByRole("button", { name: "Baixar boletins da turma" }));
    await waitFor(() => expect(click).toHaveBeenCalled());
    expect(calls.at(-1)!.url).toBe("/api/bff/academic/results/g1/report-cards?stage_id=s1");

    await user.click(screen.getByRole("button", { name: "Reabrir resultado" }));
    const dialog = screen.getByRole("alertdialog");
    const confirm = within(dialog).getByRole("button", { name: "Reabrir resultado" });
    expect(confirm).toBeDisabled();
    await user.type(within(dialog).getByLabelText("Justificativa da reabertura"), "Erro");
    await user.click(confirm);
    expect(await within(dialog).findByText("Período encerrado.")).toBeInTheDocument();
  });

  it("não salva arquivo vazio quando um gerenciador assume o download", async () => {
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    respond = () => new Response(null, { status: 204 });
    render(<ClassResultScreen initial={result()} />);
    await userEvent.click(screen.getByRole("button", { name: "Boletim de Lia Souza" }));
    await waitFor(() => expect(calls).toHaveLength(1));
    expect(click).not.toHaveBeenCalled();
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("mostra o erro do boletim ao lado do botão", async () => {
    respond = () => problem("Ainda não há etapa fechada para o boletim.");
    render(<ClassResultScreen initial={result()} />);
    await userEvent.click(screen.getByRole("button", { name: "Boletim de Lia Souza" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Ainda não há etapa fechada");
  });
});

describe("conselho de classe", () => {
  it("exige motivo para aprovar e envia só o que foi deliberado", async () => {
    const push = vi.spyOn(routerMock, "push");
    respond = () => jsonResponse(result());
    const user = userEvent.setup();
    const { container } = render(
      <CouncilForm
        today="2027-12-11"
        data={result({
          students: [
            student("e1", "Lia Souza"),
            student("e2", "Caio", { can_deliberate: false }),
            student("e3", "Rui"),
          ],
        })}
      />,
    );
    expect(screen.queryByText("Caio")).not.toBeInTheDocument();
    const save = screen.getByRole("button", { name: "Salvar e gerar ata" });
    expect(save).toBeDisabled();
    await user.type(screen.getByLabelText("Participantes"), "Direção");
    const lia = screen.getByRole("group", { name: "Deliberação sobre Lia Souza" });
    await user.click(within(lia).getByLabelText("Aprovar"));
    expect(save).toBeDisabled();
    await user.type(screen.getByLabelText("Motivo"), "Evolução");
    expect(formatViolations(await axeViolations(container))).toBe("");
    await user.click(save);
    await waitFor(() => expect(push).toHaveBeenCalledWith("/app/academico/resultados/g1"));
    expect(JSON.parse(calls[0]!.body)).toEqual({
      held_on: "2027-12-11",
      participants: "Direção",
      notes: "",
      decisions: [{ enrollment_id: "e1", choice: "approve", reason: "Evolução" }],
    });
  });

  it("refaz um conselho já registrado e mostra o erro", async () => {
    respond = () => problem("Apure o resultado antes do conselho.");
    render(
      <CouncilForm
        today="2027-12-11"
        data={result({
          council: {
            held_on: "2027-12-10",
            participants: "Direção",
            notes: "Ordinária",
            decisions: [{ enrollment_id: "e1", choice: "keep", reason: "" }],
            has_document: true,
          },
        })}
      />,
    );
    expect(screen.getByText("Conselho já registrado")).toBeInTheDocument();
    expect(screen.getByLabelText("Manter o resultado")).toBeChecked();
    await userEvent.type(screen.getByLabelText(/Registro da reunião/), "!");
    await userEvent.click(screen.getByRole("button", { name: "Salvar e gerar ata" }));
    expect(await screen.findByText("Apure o resultado antes do conselho.")).toBeInTheDocument();
  });

  it("aceita ata sem alunos em deliberação", () => {
    render(<CouncilForm today="2027-12-11" data={result({ students: [] })} />);
    expect(screen.getByText(/A ata pode ser registrada mesmo/)).toBeInTheDocument();
  });
});

const sheet = (over: Partial<ExamSheet> = {}): ExamSheet => ({
  section: {
    id: "sec",
    code: "MAT",
    subject_name: "Matemática",
    class_group_name: "5º A",
    shift_label: "Manhã",
    unit_name: "Norte",
    period_name: "2027",
    teacher_names: [],
    students_total: 1,
    lessons_total: 1,
    lessons_pending: 0,
    last_lesson_date: null,
  },
  stage: stage("s3", "Recuperação final", 3),
  result_status: "computed",
  max_value: "10.00",
  passing_grade: "5.00",
  rows: [
    {
      id: "r1",
      student_name: "Lia Souza",
      registration_number: "1",
      year_average: "4.50",
      exam_score: null,
      final_average: null,
      status: "in_recovery",
    },
  ],
  can_edit: true,
  needs_reason: false,
  locked_reason: "",
  ...over,
});
const LIST = { label: "Minhas turmas", href: "/x" };

describe("recuperação final", () => {
  it("valida, salva e mostra a nova situação", async () => {
    const [row] = sheet().rows;
    respond = () =>
      jsonResponse(
        sheet({
          rows: [{ ...row!, exam_score: "6.50", final_average: "6.50", status: "approved" }],
        }),
      );
    const user = userEvent.setup();
    const { container } = render(<ExamSheetScreen initial={sheet()} base="/b" list={LIST} />);
    const input = screen.getByLabelText("Recuperação final de Lia Souza");
    await user.type(input, "11");
    expect(screen.getByText("1 nota(s) inválida(s): use de 0 a 10.")).toBeInTheDocument();
    expect(input).toHaveAttribute("aria-invalid", "true");
    await user.clear(input);
    await user.type(input, "6,5");
    expect(formatViolations(await axeViolations(container))).toBe("");
    await user.click(screen.getByRole("button", { name: "Salvar" }));
    expect(await screen.findByText("Notas salvas.")).toBeInTheDocument();
    expect(JSON.parse(calls[0]!.body)).toEqual({
      scores: [{ id: "r1", value: "6.5" }],
      reason: "",
    });
    expect(screen.getByText("Aprovado")).toBeInTheDocument();
  });

  it("pede justificativa, descarta e mostra o erro", async () => {
    respond = () => problem("O resultado final já foi publicado.");
    const user = userEvent.setup();
    render(<ExamSheetScreen initial={sheet({ needs_reason: true })} base="/b" list={LIST} />);
    const input = screen.getByLabelText("Recuperação final de Lia Souza");
    await user.type(input, "7");
    expect(screen.getByRole("button", { name: "Salvar" })).toBeDisabled();
    await user.type(screen.getByLabelText("Justificativa da correção"), "Atraso");
    await user.click(screen.getByRole("button", { name: "Salvar" }));
    expect(await screen.findByText("O resultado final já foi publicado.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Descartar" }));
    expect(input).toHaveValue("");
  });

  it("explica quando não há alunos ou edição", () => {
    const { rerender } = render(
      <ExamSheetScreen
        initial={sheet({
          rows: [],
          result_status: "open",
          can_edit: false,
          locked_reason: "Fechada.",
        })}
        base="/b"
        list={LIST}
      />,
    );
    expect(screen.getByText("Resultado ainda não apurado")).toBeInTheDocument();
    expect(screen.getByText("Fechada.")).toBeInTheDocument();
    rerender(
      <ExamSheetScreen key="2" initial={sheet({ rows: [], stage: null })} base="/b" list={LIST} />,
    );
    expect(screen.getByText("Nenhum aluno em recuperação final")).toBeInTheDocument();
    rerender(
      <ExamSheetScreen key="3" initial={sheet({ can_edit: false })} base="/b" list={LIST} />,
    );
    expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  });
});

const transcript = (over: Partial<Transcript> = {}): Transcript => ({
  student_id: "p1",
  student_name: "Lia Souza",
  registration_number: "2027001",
  issued_at: null,
  issues_total: 0,
  years: [
    {
      prior_id: "y1",
      year: 2026,
      level_name: "4º ano",
      school_name: "Escola Anterior",
      place: "Recife/PE",
      outcome: "Aprovado",
      is_final: true,
      total_hours: "1200.00",
      attendance_pct: "92.50",
      subjects: [{ name: "Matemática", grade: "8,5", hours: "1160.00" }],
    },
    {
      prior_id: null,
      year: 2027,
      level_name: "5º ano",
      school_name: "Norte",
      place: "",
      outcome: "Cursando",
      is_final: false,
      total_hours: null,
      attendance_pct: null,
      subjects: [],
    },
  ],
  ...over,
});

describe("histórico escolar", () => {
  it("emite o PDF e atualiza a situação", async () => {
    respond = (method) =>
      method === "POST"
        ? jsonResponse({ url: "https://files.test/h", expires_in: 60, filename: "h.pdf" }, 201)
        : jsonResponse(transcript({ issued_at: "2027-12-20T12:00:00Z", issues_total: 1 }));
    const { container } = render(<TranscriptScreen initial={transcript()} />);
    expect(screen.getByText("Cursando")).toBeInTheDocument();
    expect(formatViolations(await axeViolations(container))).toBe("");
    await userEvent.click(screen.getByRole("button", { name: "Emitir histórico" }));
    expect(await screen.findByText(/1 emissão\(ões\)/)).toBeInTheDocument();
    expect(open).toHaveBeenCalledOnce();
  });

  it("edita um ano de outra escola com vírgula e sem linhas vazias", async () => {
    respond = () => jsonResponse(transcript());
    const user = userEvent.setup();
    render(<TranscriptScreen initial={transcript()} />);
    await user.click(screen.getByRole("button", { name: "Editar 2026, 4º ano" }));
    // Milhar não vira decimal: 1.160 horas continuam 1160.
    expect(screen.getByLabelText("Carga horária da disciplina 1")).toHaveValue("1160");
    await user.click(screen.getByRole("button", { name: "Disciplina" }));
    await user.click(screen.getByRole("button", { name: "Salvar" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(calls[0]).toMatchObject({ method: "PUT", url: "/api/bff/academic/prior-studies/y1" });
    expect(JSON.parse(calls[0]!.body)).toEqual({
      year: 2026,
      level_name: "4º ano",
      school_name: "Escola Anterior",
      city: "Recife",
      state: "PE",
      outcome: "Aprovado",
      total_hours: "1200",
      attendance_pct: "92.5",
      subjects: [{ name: "Matemática", grade: "8,5", hours: "1160" }],
    });
  });

  it("inclui, mostra o erro do campo e exclui", async () => {
    respond = (method) =>
      method === "POST"
        ? jsonResponse(
            {
              type: "about:blank",
              title: "x",
              status: 422,
              code: "validation_error",
              detail: "Revise.",
              errors: { city: ["Preencha este campo."] },
            },
            422,
          )
        : method === "DELETE"
          ? new Response(null, { status: 204 })
          : jsonResponse(transcript({ years: [] }));
    const user = userEvent.setup();
    render(<TranscriptScreen initial={transcript()} />);
    await user.click(screen.getByRole("button", { name: "Ano de outra escola" }));
    await user.type(screen.getByLabelText("Disciplina 1"), "Arte");
    await user.type(screen.getByLabelText("Nota ou conceito da disciplina 1"), "B");
    await user.type(screen.getByLabelText("Carga horária da disciplina 1"), "40");
    await user.click(screen.getByRole("button", { name: "Disciplina" }));
    await user.click(screen.getByRole("button", { name: "Remover a disciplina 2" }));
    await user.click(screen.getByRole("button", { name: "Salvar" }));
    expect(await screen.findByText("Preencha este campo.")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Voltar" }));
    await user.click(screen.getByRole("button", { name: "Excluir 2026, 4º ano" }));
    await user.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Excluir" }),
    );
    await waitFor(() => expect(screen.queryByRole("table")).not.toBeInTheDocument());
    expect(screen.getByRole("button", { name: "Emitir histórico" })).toBeDisabled();
  });
});

const cell = (over: Partial<ReportCard["subjects"][number]["stages"][number]> = {}) => ({
  stage_id: "s1",
  is_closed: true,
  grade: "8.00",
  recovery_score: null,
  concept: "",
  report: "",
  absent_hours: "2.00",
  ...over,
});
const OPEN = { is_closed: false, grade: null, absent_hours: null };
const card = (over: Partial<ReportCard> = {}): ReportCard => ({
  enrollment_id: "e1",
  period_name: "2027",
  class_group_name: "5º A",
  stages: STAGES,
  has_content: true,
  result: null,
  attendance_pct: null,
  subjects: [
    {
      subject_name: "Matemática",
      final: null,
      stages: [cell({ recovery_score: "8.00" }), cell(OPEN)],
    },
    {
      subject_name: "Projeto",
      final: null,
      stages: [cell({ grade: null, report: "Participa." }), cell(OPEN)],
    },
  ],
  ...over,
});

describe("boletim no portal", () => {
  it("abre na última etapa fechada e esconde a nota da etapa em aberto", async () => {
    const { container } = render(<PortalReportCard card={card()} studentId="p1" />);
    const list = screen.getByRole("list", { name: "Notas de 1º semestre" });
    expect(list).toHaveTextContent("8,0");
    expect(list).toHaveTextContent("Recuperação: 8,0");
    expect(list).toHaveTextContent("Participa.");
    expect(formatViolations(await axeViolations(container))).toBe("");
    await userEvent.click(screen.getByRole("tab", { name: "2º semestre" }));
    expect(screen.getAllByText("Etapa ainda não fechada")).toHaveLength(2);
    expect(screen.queryByRole("button", { name: /Baixar boletim/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("tab", { name: "Ano" })).not.toBeInTheDocument();
  });

  it("mostra o resultado publicado", () => {
    const base = card();
    render(
      <PortalReportCard
        studentId="p1"
        card={card({
          result: "approved",
          attendance_pct: "92.50",
          subjects: [
            {
              ...base.subjects[0]!,
              final: {
                year_average: "4.50",
                exam_score: "6.00",
                final_average: "6.00",
                concept: "",
                absent_hours: "2.00",
                status: "approved",
              },
            },
            base.subjects[1]!,
          ],
        })}
      />,
    );
    expect(screen.getByRole("list", { name: "Resultado do ano" })).toHaveTextContent(
      "recuperação final 6,0",
    );
    expect(screen.getByText("Frequência no ano: 92,5%")).toBeInTheDocument();
  });
});

describe("painel e rótulos", () => {
  it("leva a apuração ao painel", () => {
    const { actions } = buildDashboard({
      today: "2027-12-10",
      results: [
        { status: "open", pending_total: 0 },
        { status: "open", pending_total: 2 },
        { status: "computed", pending_total: 0 },
        { status: "published", pending_total: 0 },
      ],
    });
    expect(actions.map((a) => a.title)).toEqual([
      "1 resultado por publicar",
      "1 turma pronta para apurar o resultado",
    ]);
  });

  it("formata", () => {
    expect([formatFinal("8.00"), formatFinal("7.25"), formatFinal(null)]).toEqual([
      "8,0",
      "7,25",
      "—",
    ]);
    expect(resultStatus("outro").label).toBe("outro");
  });
});
