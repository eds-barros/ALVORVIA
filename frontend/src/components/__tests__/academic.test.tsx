import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  DiaryScreen,
  LessonList,
  LessonScreen,
  SectionCards,
  TEACHER_AREA,
} from "@/components/academic/diary";
import { PortalAcademicSummary } from "@/components/academic/portal-summary";
import { PortalFrequencyCard } from "@/components/academic/portal-frequency";
import {
  absenceUsage,
  attendanceLabel,
  attendanceShort,
  formatHours,
  formatPct,
  isTeacherOnly,
  lessonStatus,
  sectionTitle,
} from "@/lib/academic";
import type { components } from "@/lib/api/schema";
import { buildDashboard } from "@/lib/dashboard";
import { axeViolations, formatViolations } from "@/test/axe";
import { jsonResponse } from "@/test/jwt";
import { routerMock } from "@/test/mocks/next-navigation";

type S = components["schemas"];
const TODAY = "2027-03-10";

const calls: { url: string; method: string; body: string }[] = [];
let respond: (method: string) => Response;
beforeEach(() => {
  calls.length = 0;
  respond = () => jsonResponse({ lesson: { id: "new" } });
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      const method = init?.method ?? "GET";
      calls.push({ url, method, body: String(init?.body ?? "") });
      return respond(method);
    }),
  );
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const section: S["DiarySection"] = {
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
  lessons_pending: 1,
  last_lesson_date: TODAY,
};
const lesson: S["Lesson"] = {
  id: "l1",
  section_id: "s1",
  date: TODAY,
  class_hours: "2.00",
  plan: "Frações",
  content: "",
  attendance_taken_at: null,
  absent_total: 0,
};
const roster: S["RosterEntry"][] = [
  {
    section_enrollment_id: "a",
    student_name: "Ana Lima",
    registration_number: "1",
    accommodations: ["Sentar na frente"],
    status: "present",
    justification: "",
  },
  {
    section_enrollment_id: "b",
    student_name: "Beto Reis",
    registration_number: "2",
    accommodations: [],
    status: "present",
    justification: "",
  },
];
const detail = (over: Partial<S["LessonDetail"]> = {}): S["LessonDetail"] => ({
  lesson,
  section,
  roster,
  can_edit: true,
  needs_reason: false,
  locked_reason: "",
  ...over,
});
const show = (over: Partial<S["LessonDetail"]> = {}) =>
  render(<LessonScreen detail={detail(over)} today={TODAY} area={TEACHER_AREA} />);
const click = (name: string | RegExp) => userEvent.click(screen.getByRole("button", { name }));

describe("rótulos", () => {
  it("formata horas, percentuais, situação e limite de faltas", () => {
    expect(formatHours("1.50")).toBe("1,5");
    expect(formatPct(null)).toBe("—");
    expect(formatPct("87.50")).toBe("87,5%");
    expect(attendanceLabel("justified")).toBe("falta justificada");
    expect(attendanceLabel("x")).toBe("x");
    expect(attendanceShort("x")).toBe("x");
    expect(lessonStatus({ date: "2027-03-11", attendance_taken_at: null }, TODAY).label).toBe(
      "Planejada",
    );
    expect(lessonStatus(lesson, TODAY).tone).toBe("warning");
    expect(absenceUsage("4", "10").tone).toBe("success");
    expect(absenceUsage("5", "10")).toEqual({ pct: 50, tone: "warning" });
    expect(absenceUsage("9", "10").tone).toBe("danger");
    expect(absenceUsage("1", "0").pct).toBe(0);
    expect(sectionTitle({ class_group_name: "", subject_name: "Cálculo I" })).toBe("Cálculo I");
    expect(isTeacherOnly(["teacher"])).toBe(true);
    expect(isTeacherOnly(["teacher", "director"])).toBe(false);
    expect(isTeacherOnly([])).toBe(false);
  });

  it("leva faltas e chamadas pendentes ao painel, sem repetir aluno nem alerta antigo", () => {
    const { actions } = buildDashboard({
      today: TODAY,
      diaries: [{ lessons_pending: 2 }, { lessons_pending: 0 }],
      attendanceAlerts: [
        { enrollment_id: "e1", created_at: "2027-03-09T10:00:00Z" },
        { enrollment_id: "e1", created_at: "2027-03-08T10:00:00Z" },
        { enrollment_id: "e2", created_at: "2027-01-08T10:00:00Z" },
      ],
    });
    expect(actions.map((a) => a.title)).toEqual([
      expect.stringMatching(/^1 aluno perto/),
      expect.stringMatching(/^2 aulas sem chamada/),
    ]);
  });
});

describe("chamada", () => {
  it("começa com todos presentes, alterna a falta com um toque e grava tudo", async () => {
    const { container } = show();
    expect(screen.getByText("Adaptação em sala")).toBeInTheDocument();
    await click("Beto Reis, presente");
    expect(screen.getByRole("button", { name: "Beto Reis, falta" })).toBeInTheDocument();
    const violations = await axeViolations(container);
    expect(violations, formatViolations(violations)).toEqual([]);
    await click("Salvar chamada");
    expect(await screen.findByText("Chamada salva")).toBeInTheDocument();
    expect(calls[0]).toMatchObject({ method: "PUT" });
    expect(calls[0]!.url).toContain("academic/lessons/l1/attendance");
    expect(JSON.parse(calls[0]!.body)).toEqual({
      entries: [
        { section_enrollment_id: "a", status: "present", justification: "" },
        { section_enrollment_id: "b", status: "absent", justification: "" },
      ],
      reason: "",
    });
  });

  it("exige o motivo da falta justificada", async () => {
    show();
    await click("Ana Lima, presente");
    await click("Justificar a falta de Ana Lima");
    expect(screen.getByRole("button", { name: "Salvar chamada" })).toBeDisabled();
    await userEvent.type(screen.getByLabelText(/Motivo da falta/), "Consulta");
    await click("Salvar chamada");
    await waitFor(() => expect(calls).toHaveLength(1));
    expect(JSON.parse(calls[0]!.body).entries[0]).toEqual({
      section_enrollment_id: "a",
      status: "justified",
      justification: "Consulta",
    });
    await click("Remover a justificativa da falta de Ana Lima");
    expect(screen.queryByLabelText(/Motivo da falta/)).not.toBeInTheDocument();
  });

  it("pede justificativa à Direção e mostra o erro da API", async () => {
    respond = () => jsonResponse({ code: "x", detail: "Etapa fechada.", errors: {} }, 409);
    show({ needs_reason: true });
    expect(screen.getByRole("button", { name: "Salvar chamada" })).toBeDisabled();
    await userEvent.type(screen.getByLabelText(/Justificativa da correção/), "Erro de lançamento");
    await click("Salvar chamada");
    expect(await screen.findByText("Etapa fechada.")).toBeInTheDocument();
    expect(screen.queryByText("Chamada salva")).not.toBeInTheDocument();
  });

  it("bloqueia quem só consulta e a aula futura", () => {
    const { unmount } = show({ can_edit: false, locked_reason: "O prazo terminou." });
    expect(screen.getByText("O prazo terminou.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Ana Lima, presente" })).toBeDisabled();
    expect(screen.queryByRole("button", { name: "Salvar chamada" })).not.toBeInTheDocument();
    unmount();
    show({ lesson: { ...lesson, date: "2027-03-20" } });
    expect(screen.getByText("A chamada abre no dia da aula.")).toBeInTheDocument();
  });

  it("avisa quando não havia alunos", () => {
    show({ roster: [] });
    expect(screen.getByText("Nenhum aluno nesta data")).toBeInTheDocument();
  });
});

describe("aula", () => {
  it("registra e abre a chamada da aula criada", async () => {
    const push = vi.spyOn(routerMock, "push");
    const { container } = render(<SectionCards sections={[section]} today={TODAY} />);
    expect(screen.getByText("1 sem chamada")).toBeInTheDocument();
    const violations = await axeViolations(container);
    expect(violations, formatViolations(violations)).toEqual([]);
    await click("Registrar aula");
    const hours = screen.getByLabelText(/Carga/);
    await userEvent.clear(hours);
    await userEvent.type(hours, "1,5");
    await click("Salvar");
    await waitFor(() => expect(push).toHaveBeenCalledWith("/app/professor/aulas/new"));
    expect(calls[0]!.method).toBe("POST");
    expect(JSON.parse(calls[0]!.body)).toMatchObject({ date: TODAY, class_hours: "1.5" });
  });

  it("não muda a data depois da chamada e mantém a data no envio", async () => {
    show({ lesson: { ...lesson, attendance_taken_at: "2027-03-10T12:00:00Z" } });
    expect(screen.queryByRole("button", { name: "Excluir aula" })).not.toBeInTheDocument();
    await click("Editar aula");
    expect(screen.getByLabelText(/^Data/)).toBeDisabled();
    await userEvent.type(screen.getByLabelText(/Conteúdo dado/), "Frações");
    await click("Salvar");
    await waitFor(() => expect(calls).toHaveLength(1));
    expect(JSON.parse(calls[0]!.body)).toMatchObject({ date: TODAY, content: "Frações" });
  });

  it("mostra o erro do campo ao registrar", async () => {
    respond = () => jsonResponse({ code: "x", detail: "Dia não letivo.", errors: {} }, 400);
    render(<SectionCards sections={[section]} today={TODAY} />);
    await click("Registrar aula");
    await click("Salvar");
    expect(await screen.findByText("Dia não letivo.")).toBeInTheDocument();
    await click("Voltar");
    expect(screen.queryByText("Dia não letivo.")).not.toBeInTheDocument();
  });

  it("exclui com justificativa quando a Direção corrige", async () => {
    const push = vi.spyOn(routerMock, "push");
    respond = () => new Response(null, { status: 204 });
    show({
      needs_reason: true,
      lesson: { ...lesson, attendance_taken_at: "2027-03-10T12:00:00Z" },
    });
    await click("Excluir aula");
    expect(screen.getByRole("button", { name: "Excluir" })).toBeDisabled();
    await userEvent.type(screen.getByLabelText("Justificativa"), "Aula duplicada");
    await click("Excluir");
    await waitFor(() => expect(push).toHaveBeenCalledWith("/app/professor/turmas/s1"));
    expect(calls[0]!.method).toBe("DELETE");
    expect(calls[0]!.url).toContain("reason=Aula+duplicada");
  });
});

describe("diário e portal", () => {
  const diary: S["Diary"] = {
    section,
    stages: [],
    lessons: [
      { ...lesson, attendance_taken_at: "2027-03-10T12:00:00Z", absent_total: 1 },
      { ...lesson, id: "l2" },
    ],
    students: [
      {
        section_enrollment_id: "a",
        student_name: "Ana Lima",
        registration_number: "1",
        is_current: false,
        given_hours: "2.00",
        absent_hours: "2.00",
        justified_hours: "0.00",
        attendance_pct: "0.00",
      },
    ],
    can_edit: true,
    can_override: false,
  };

  it("lista as aulas e a frequência por aluno", async () => {
    const { container } = render(<DiaryScreen diary={diary} today={TODAY} area={TEACHER_AREA} />);
    expect(screen.getByText("Chamada feita")).toBeInTheDocument();
    expect(screen.getByText("1 falta(s)")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("tab", { name: "Frequência" }));
    expect(screen.getByText(/saiu da turma/)).toBeInTheDocument();
    const violations = await axeViolations(container);
    expect(violations, formatViolations(violations)).toEqual([]);
  });

  it("explica o diário vazio e não oferece registro a quem só consulta", async () => {
    render(
      <DiaryScreen
        diary={{ ...diary, lessons: [], students: [], can_edit: false }}
        today={TODAY}
        area={TEACHER_AREA}
      />,
    );
    expect(screen.getByText("Nenhuma aula registrada")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Registrar aula" })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("tab", { name: "Frequência" }));
    expect(screen.getByText("Nenhum aluno na turma")).toBeInTheDocument();
  });

  it("identifica a turma quando a lista mistura diários", () => {
    render(
      <LessonList
        lessons={[lesson]}
        sections={[section]}
        today={TODAY}
        area={TEACHER_AREA}
        label="Hoje"
      />,
    );
    expect(screen.getByText(/5º A · Matemática/)).toBeInTheDocument();
  });

  it("mostra à família a presença e o limite de faltas", async () => {
    const { container } = render(
      <PortalFrequencyCard
        item={{
          enrollment_id: "e1",
          period_name: "2027",
          class_group_name: "5º A",
          given_hours: "20.00",
          absent_hours: "5.00",
          attendance_pct: "75.00",
          limit_hours: "10.00",
          min_attendance_pct: "75.00",
          subjects: [
            {
              subject_name: "Matemática",
              given_hours: "20.00",
              absent_hours: "5.00",
              justified_hours: "2.00",
              attendance_pct: "75.00",
            },
          ],
        }}
      />,
    );
    expect(screen.getByText("50% do limite de faltas")).toBeInTheDocument();
    expect(screen.getByText(/2 justificada/)).toBeInTheDocument();
    const violations = await axeViolations(container);
    expect(violations, formatViolations(violations)).toEqual([]);
  });
});

describe("PortalAcademicSummary", () => {
  const current = {
    enrollment_id: "e1",
    period_name: "2027",
    class_group_name: "2º A",
    attendance_pct: "96.0",
    absent_hours: "2.00",
    limit_hours: "50.00",
    latest_grade: {
      subject_name: "Matemática",
      stage_name: "1º bimestre",
      grade: "8.50",
      concept: "",
      closed_on: "2027-04-30",
    },
  };

  it("mostra a frequência e a última nota", async () => {
    const { container } = render(<PortalAcademicSummary current={current} />);
    expect(screen.getByText("96%")).toBeInTheDocument();
    expect(screen.getByText("8,5")).toBeInTheDocument();
    expect(screen.getByText("Matemática, 1º bimestre")).toBeInTheDocument();
    expect(screen.queryByText(/limite de faltas/)).toBeNull();
    expect(formatViolations(await axeViolations(container))).toBe("");
  });

  it("avisa sobre faltas e aceita conceito e parecer", () => {
    const { rerender } = render(
      <PortalAcademicSummary
        current={{
          ...current,
          absent_hours: "45.00",
          latest_grade: { ...current.latest_grade, grade: null, concept: "B" },
        }}
      />,
    );
    expect(screen.getByText("90% do limite de faltas")).toBeInTheDocument();
    expect(screen.getByText("B")).toBeInTheDocument();
    rerender(
      <PortalAcademicSummary
        current={{ ...current, latest_grade: { ...current.latest_grade, grade: null } }}
      />,
    );
    expect(screen.getByText("Parecer")).toBeInTheDocument();
  });

  it("explica quando ainda não há chamada nem etapa fechada", () => {
    render(
      <PortalAcademicSummary current={{ ...current, attendance_pct: null, latest_grade: null }} />,
    );
    expect(screen.getByText("Ainda sem chamadas")).toBeInTheDocument();
    expect(screen.getByText("Aparece quando a primeira etapa fechar")).toBeInTheDocument();
  });
});
