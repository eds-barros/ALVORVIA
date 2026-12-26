import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ExamSchedule } from "@/components/academic/exam-schedule";
import { PortalExams } from "@/components/academic/portal-exams";
import {
  examClasses,
  examDay,
  examTitle,
  nextExams,
  type Exam,
  type ExamClassOption,
  type PortalExam,
} from "@/lib/exams";
import { axeViolations, formatViolations } from "@/test/axe";
import { jsonResponse } from "@/test/jwt";
import { routerMock } from "@/test/mocks/next-navigation";

const calls: { url: string; method: string; body: unknown }[] = [];

function stubFetch(handler: () => Response = () => jsonResponse({})) {
  calls.length = 0;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      calls.push({
        url,
        method: init?.method ?? "GET",
        body: init?.body ? JSON.parse(String(init.body)) : undefined,
      });
      return handler();
    }),
  );
}

beforeEach(() => {
  vi.spyOn(routerMock, "refresh");
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const EXAM: Exam = {
  id: "e1",
  section_id: "s1",
  class_group_id: "c1",
  unit_id: "u1",
  unit_name: "Centro",
  class_group_name: "10º A",
  subject_name: "Matemática",
  name: "Prova bimestral",
  date: "2027-03-15",
  start_time: "08:00",
  content: "Frações",
  is_published: true,
};
const DRAFT: Exam = {
  ...EXAM,
  id: "e2",
  class_group_id: "c2",
  class_group_name: "2º A",
  subject_name: "Português",
  start_time: null,
  content: "",
  is_published: false,
};
const OPTION: ExamClassOption = {
  id: "c1",
  name: "10º A",
  unit_id: "u1",
  unit_name: "Centro",
  period_name: "2027",
  is_class_group: true,
  sections: [
    { id: "s1", subject_name: "Matemática" },
    { id: "s2", subject_name: "Português" },
  ],
};
const OTHER: ExamClassOption = {
  ...OPTION,
  id: "c2",
  name: "2º A",
  unit_id: "u2",
  unit_name: "Norte",
  sections: [{ id: "s3", subject_name: "História" }],
};

const portal = (id: string, date: string, subject_name: string): PortalExam => ({
  id,
  subject_name,
  class_group_name: "10º A",
  name: "Prova bimestral",
  date,
  start_time: null,
  content: "",
});

describe("lib/exams", () => {
  it("escreve o dia por extenso, com hoje e amanhã", () => {
    expect(examDay("2027-03-15", "2027-03-15")).toBe("Hoje, segunda-feira, 15/03/2027");
    expect(examDay("2027-04-01", "2027-03-31")).toBe("Amanhã, quinta-feira, 01/04/2027");
    expect(examDay("2027-03-21", "2027-03-15")).toBe("Domingo, 21/03/2027");
    expect(examTitle(EXAM)).toBe("Matemática, Prova bimestral às 08:00");
  });

  it("separa as turmas e as provas do próximo dia", () => {
    expect(examClasses([EXAM, DRAFT, EXAM, { ...EXAM, class_group_id: null }])).toEqual([
      { id: "c2", name: "2º A" },
      { id: "c1", name: "10º A" },
    ]);
    const list = [
      portal("1", "2027-03-10", "A"),
      portal("2", "2027-03-15", "B"),
      portal("3", "2027-03-15", "C"),
      portal("4", "2027-03-16", "D"),
    ];
    expect(nextExams(list, "2027-03-11").map((e) => e.id)).toEqual(["2", "3"]);
    expect(nextExams(list, "2027-04-01")).toEqual([]);
  });
});

describe("ExamSchedule", () => {
  const props = {
    exams: [EXAM, DRAFT],
    options: [OPTION, OTHER],
    defaultClassId: "",
    from: "2026-01-01",
    to: "2026-12-31",
  };

  it("quem só consulta não vê ações", async () => {
    const { container } = render(
      <ExamSchedule {...props} exams={[EXAM]} options={[]} canManage={false} />,
    );
    expect(screen.getByRole("table")).toHaveTextContent("segunda-feira, 08:00");
    expect(screen.queryByRole("button")).toBeNull();
    expect(formatViolations(await axeViolations(container))).toBe("");
  });

  it("marca as provas da turma, uma linha por disciplina", async () => {
    stubFetch(() => jsonResponse([EXAM, DRAFT], 201));
    const user = userEvent.setup();
    render(<ExamSchedule {...props} canManage />);
    await user.click(screen.getByRole("button", { name: "Marcar provas" }));
    const dialog = screen.getByRole("dialog");
    expect(formatViolations(await axeViolations(dialog))).toBe("");
    const save = within(dialog).getByRole("button", { name: "Salvar provas" });
    const math = within(dialog).getByRole("group", { name: "Matemática" });
    const port = within(dialog).getByRole("group", { name: "Português" });

    await user.type(within(math).getByLabelText(/Matéria/), "Frações");
    await user.click(save);
    expect(dialog).toHaveTextContent("Informe a data de Matemática.");
    await user.type(within(math).getByLabelText("Data"), "2027-03-15");
    await user.click(save);
    expect(dialog).toHaveTextContent("Informe o nome da prova.");
    await user.type(within(dialog).getByLabelText("Nome da prova"), "Prova final");
    await user.type(within(port).getByLabelText("Data"), "2027-03-16");
    await user.type(within(port).getByLabelText(/Início/), "10:00");
    await user.click(save);
    expect(calls).toEqual([
      {
        url: "/api/bff/academic/exams",
        method: "POST",
        body: {
          name: "Prova final",
          is_published: true,
          items: [
            { section_id: "s1", date: "2027-03-15", start_time: null, content: "Frações" },
            { section_id: "s2", date: "2027-03-16", start_time: "10:00", content: "" },
          ],
        },
      },
    ]);
    expect(routerMock.refresh).toHaveBeenCalled();
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByText("2 prova(s) marcada(s)")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Ver o calendário de 2027" })).toHaveAttribute(
      "href",
      "/app/calendario?date_from=2027-01-01&date_to=2027-12-31",
    );
  });

  it("troca de turma, exige uma data e mostra a recusa da API", async () => {
    stubFetch(() =>
      jsonResponse(
        {
          type: "about:blank",
          title: "Erro",
          status: 400,
          code: "not_school_day",
          detail: "História: 21/03/2027 não é dia letivo do período.",
          errors: { date: ["História: 21/03/2027 não é dia letivo do período."] },
        },
        400,
      ),
    );
    const user = userEvent.setup();
    render(<ExamSchedule {...props} canManage defaultClassId="c2" />);
    await user.click(screen.getByRole("button", { name: "Marcar provas" }));
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByLabelText("Turma")).toHaveDisplayValue("2º A, Norte");
    await user.selectOptions(within(dialog).getByLabelText("Turma"), "c1");
    expect(within(dialog).queryByRole("group", { name: "História" })).toBeNull();
    await user.selectOptions(within(dialog).getByLabelText("Turma"), "c2");
    await user.type(within(dialog).getByLabelText("Nome da prova"), "Prova");
    await user.click(within(dialog).getByRole("button", { name: "Salvar provas" }));
    expect(dialog).toHaveTextContent("Informe a data de pelo menos uma disciplina.");
    await user.type(within(dialog).getByLabelText("Data"), "2027-03-21");
    await user.click(within(dialog).getByRole("button", { name: "Salvar provas" }));
    expect(dialog).toHaveTextContent("História: 21/03/2027 não é dia letivo do período.");
  });

  it("edita, remove e publica os rascunhos", async () => {
    stubFetch();
    const user = userEvent.setup();
    render(<ExamSchedule {...props} canManage />);
    await user.click(screen.getByRole("button", { name: /^Editar .* Português/ }));
    await user.click(screen.getByRole("checkbox", { name: /Publicar no portal/ }));
    await user.click(screen.getByRole("button", { name: "Salvar prova" }));
    expect(calls.at(-1)).toEqual({
      url: "/api/bff/academic/exams/e2",
      method: "PUT",
      body: {
        name: "Prova bimestral",
        date: "2027-03-15",
        start_time: null,
        content: "",
        is_published: true,
      },
    });
    await user.click(screen.getByRole("button", { name: /^Remover .* Matemática/ }));
    expect(screen.getByText(/alunos e responsáveis são avisados/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Remover prova" }));
    expect(calls.at(-1)).toMatchObject({ url: "/api/bff/academic/exams/e1", method: "DELETE" });
    await user.click(screen.getByRole("button", { name: /^Remover .* Português/ }));
    expect(screen.queryByText(/são avisados/)).not.toBeInTheDocument(); // rascunho
    await user.click(screen.getByRole("button", { name: "Cancelar" }));
    await user.click(screen.getByRole("button", { name: "Publicar 1 em rascunho" }));
    await user.click(screen.getByRole("button", { name: "Publicar provas" }));
    expect(calls.at(-1)).toMatchObject({
      url: "/api/bff/academic/exams/publish",
      body: { ids: ["e2"] },
    });
  });

  it("orienta quando não há turma e avisa quando a remoção falha", async () => {
    stubFetch(() => jsonResponse({ code: "error", detail: "Falhou" }, 500));
    const user = userEvent.setup();
    const { rerender } = render(<ExamSchedule {...props} exams={[]} options={[]} canManage />);
    expect(screen.getByRole("button", { name: "Marcar provas" })).toBeDisabled();
    expect(screen.getByText(/cadastre uma turma com disciplinas/)).toBeInTheDocument();
    expect(screen.getByText("Nenhuma prova no intervalo.")).toBeInTheDocument();
    rerender(<ExamSchedule {...props} canManage />);
    await user.click(screen.getByRole("button", { name: /^Remover .* Matemática/ }));
    await user.click(screen.getByRole("button", { name: "Remover prova" }));
    expect(await screen.findByText("Não foi possível concluir")).toBeInTheDocument();
  });
});

describe("PortalExams", () => {
  it("lista as próximas por dia e recolhe as anteriores", async () => {
    const exams = [
      portal("1", "2027-03-10", "História"),
      { ...portal("2", "2027-03-15", "Matemática"), start_time: "08:00", content: "Frações" },
      portal("3", "2027-03-15", "Português"),
    ];
    const { container } = render(<PortalExams exams={exams} today="2027-03-14" />);
    expect(screen.getAllByText("Amanhã, segunda-feira, 15/03/2027")).toHaveLength(1);
    expect(container).toHaveTextContent("Matemática, Prova bimestral, às 08:00");
    expect(container).toHaveTextContent("Matéria: Frações");
    expect(container).toHaveTextContent("Português, Prova bimestral, no horário da aula");
    expect(screen.getByText("Provas anteriores (1)").closest("details")).not.toHaveAttribute(
      "open",
    );
    expect(formatViolations(await axeViolations(container))).toBe("");
  });

  it("diz quando não há prova marcada", () => {
    render(<PortalExams exams={[]} today="2027-03-14" />);
    expect(screen.getByText("Nenhuma prova marcada por enquanto.")).toBeInTheDocument();
  });
});
