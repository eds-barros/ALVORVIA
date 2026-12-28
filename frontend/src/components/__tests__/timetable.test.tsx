import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { BellSchedules } from "@/components/scheduling/bell-schedules";
import { TimetableClasses } from "@/components/scheduling/timetable-classes";
import { TimetableEditor } from "@/components/scheduling/timetable-editor";
import { TodayLessons } from "@/components/scheduling/today-lessons";
import { WeekGrid } from "@/components/scheduling/week-grid";
import { bff } from "@/lib/client/bff";
import { activeNavItemId, BACKOFFICE_NAV } from "@/lib/navigation";
import {
  lessonsByDay,
  pickVersion,
  type BellSchedule,
  type TimetableClassDetail,
  type TimetableDetail,
  type WeekLesson,
} from "@/lib/timetable";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), refresh: vi.fn() }),
}));
vi.mock("@/lib/client/bff", () => ({ bff: vi.fn(), redirectToLogin: vi.fn() }));

const BELL: BellSchedule = {
  id: "b1",
  unit_id: "u1",
  unit_name: "Sede",
  name: "Manhã",
  has_saturday: false,
  is_locked: false,
  timetable_count: 1,
  slots: [
    { id: "s1", start_time: "07:30", end_time: "08:20" },
    { id: "s2", start_time: "08:40", end_time: "09:30" },
  ],
};
const DRAFT: TimetableDetail = {
  id: "t1",
  status: "draft",
  valid_from: "2027-02-01",
  valid_until: null,
  is_current: false,
  owner_id: "g1",
  bell_schedule: BELL,
  entries: [{ id: "e1", weekday: 1, slot_id: "s1", section_id: "mat", room_id: null }],
  conflicts: [],
};
const DETAIL: TimetableClassDetail = {
  id: "g1",
  name: "1º A",
  unit_name: "Sede",
  period_name: "2027",
  period_start: "2027-02-01",
  period_end: "2027-12-15",
  shift_label: "Manhã",
  can_manage: true,
  sections: [
    { id: "mat", subject_name: "Matemática", teacher_names: ["Ana"], default_room_name: "Sala 1" },
    { id: "por", subject_name: "Português", teacher_names: [], default_room_name: "Sala 1" },
  ],
  rooms: [{ id: "r1", name: "Quadra" }],
  bell_schedules: [{ id: "b1", name: "Manhã" }],
  versions: [DRAFT],
};
const LESSON: WeekLesson = {
  id: "e1",
  weekday: 1,
  start_time: "07:30",
  end_time: "08:20",
  subject_name: "Matemática",
  class_group_name: "1º A",
  room_name: "Sala 1",
  teacher_names: ["Ana"],
  section_id: "mat",
  starts_on: null,
  is_today: true,
};

describe("Quadro de horários", () => {
  beforeEach(() => {
    vi.mocked(bff).mockReset().mockResolvedValue({ ok: true, status: 200, data: undefined });
  });

  it("inclui uma aula no horário vazio e permite dividir a turma", async () => {
    const user = userEvent.setup();
    render(<TimetableEditor timetable={DRAFT} detail={DETAIL} />);
    expect(screen.getByText("Intervalo, das 08:20 às 08:40")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Terça-feira, 08:40: sem aula. Alterar" }));
    const dialog = within(screen.getByRole("dialog"));
    await user.selectOptions(dialog.getByLabelText("Disciplina"), "por");
    expect(dialog.getByText("Sem professor alocado")).toBeInTheDocument();
    await user.click(dialog.getByRole("button", { name: "Dividir a turma neste horário" }));
    await user.selectOptions(dialog.getByLabelText("Disciplina (parte 2)"), "mat");
    await user.selectOptions(dialog.getByLabelText("Sala (parte 2)"), "r1");
    await user.click(dialog.getByRole("button", { name: "Salvar aula" }));
    expect(bff).toHaveBeenCalledWith("PUT", "scheduling/timetables/t1/cells", {
      weekday: 2,
      slot_id: "s2",
      lessons: [
        { section_id: "por", room_id: null },
        { section_id: "mat", room_id: "r1" },
      ],
    });
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  });

  it("explica o conflito e não deixa publicar", () => {
    const conflict = {
      kind: "teacher" as const,
      entry_ids: ["e1"],
      weekday: 1,
      start_time: "07:30",
      resource_name: "Ana",
      other_class: "1º B",
      other_start_time: "07:30",
      other_end_time: "08:20",
    };
    render(<TimetableEditor timetable={{ ...DRAFT, conflicts: [conflict] }} detail={DETAIL} />);
    expect(screen.getByText("1 conflito a resolver")).toBeInTheDocument();
    expect(
      screen.getByText("Segunda-feira, 07:30: Ana já dá aula para 1º B das 07:30 às 08:20."),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Publicar" })).toBeDisabled();
  });

  it("publica depois de confirmar", async () => {
    const user = userEvent.setup();
    render(<TimetableEditor timetable={DRAFT} detail={DETAIL} />);
    await user.click(screen.getByRole("button", { name: "Publicar" }));
    const dialog = within(screen.getByRole("alertdialog"));
    expect(dialog.getByText(/a partir de 01\/02\/2027/)).toBeInTheDocument();
    await user.click(dialog.getByRole("button", { name: "Publicar" }));
    expect(bff).toHaveBeenCalledWith("POST", "scheduling/timetables/t1/publish");
  });

  it("mostra a versão publicada só para leitura", () => {
    render(<TimetableEditor timetable={{ ...DRAFT, status: "published" }} detail={DETAIL} />);
    expect(screen.queryAllByRole("button")).toHaveLength(0);
    expect(screen.getAllByText("Sem aula").length).toBeGreaterThan(0);
  });

  it("não muda os horários usados em quadro publicado", async () => {
    const user = userEvent.setup();
    render(
      <BellSchedules
        items={[{ ...BELL, is_locked: true }]}
        units={[{ id: "u1", name: "Sede" }]}
        canManage
      />,
    );
    expect(screen.queryByRole("button", { name: "Excluir Manhã" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Editar Manhã" }));
    expect(screen.getByLabelText("Início da 1ª aula")).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "Cancelar" }));
    await user.click(screen.getByRole("button", { name: "Duplicar Manhã" }));
    await user.click(screen.getByRole("button", { name: "Incluir aula" }));
    expect(screen.getByLabelText("Início da 3ª aula")).toHaveValue("09:30");
    await user.type(screen.getByLabelText("Fim da 3ª aula"), "10:20");
    await user.click(screen.getByRole("button", { name: "Salvar horários" }));
    expect(bff).toHaveBeenCalledWith(
      "POST",
      "scheduling/bell-schedules",
      expect.objectContaining({
        name: "Manhã (cópia)",
        unit_id: "u1",
        slots: expect.arrayContaining([{ id: null, start_time: "09:30", end_time: "10:20" }]),
      }),
    );
  });

  it("resume a situação de cada turma", () => {
    render(
      <TimetableClasses
        rows={[
          {
            id: "g1",
            name: "1º A",
            is_class_group: true,
            unit_id: "u1",
            unit_name: "Sede",
            period_name: "2027",
            shift_label: "Manhã",
            current_from: "2027-02-01",
            next_from: null,
            has_draft: true,
            conflicts: 2,
            can_manage: true,
          },
        ]}
      />,
    );
    for (const text of ["Em vigor desde 01/02/2027", "Rascunho aberto", "2 conflitos"])
      expect(screen.getByText(text)).toBeInTheDocument();
  });

  it("mostra o dia do professor e a semana da família sem o nome do professor", () => {
    const { rerender } = render(<TodayLessons lessons={[LESSON]} />);
    expect(screen.getByRole("link", { name: "Matemática, 1º A" })).toHaveAttribute(
      "href",
      "/app/professor/turmas/mat",
    );
    rerender(<TodayLessons lessons={[{ ...LESSON, is_today: false }]} />);
    expect(screen.getByText("Nenhuma aula no quadro para hoje.")).toBeInTheDocument();
    rerender(<WeekGrid lessons={[{ ...LESSON, starts_on: "2027-02-01" }]} show={["room"]} />);
    expect(screen.getByText("Sala 1")).toBeInTheDocument();
    expect(screen.queryByText("Ana")).not.toBeInTheDocument();
    expect(screen.getByText("Vale a partir de 01/02/2027")).toBeInTheDocument();
  });

  it("escolhe a versão, ordena o dia e marca o menu", () => {
    const current = { ...DRAFT, id: "t0", status: "published" as const, is_current: true };
    expect(pickVersion([current, DRAFT], "")?.id).toBe("t1");
    expect(pickVersion([current, DRAFT], "t0")?.id).toBe("t0");
    const [day] = lessonsByDay([{ ...LESSON, start_time: "10:00" }, LESSON]);
    expect(day!.lessons.map((x) => x.start_time)).toEqual(["07:30", "10:00"]);
    expect(activeNavItemId(BACKOFFICE_NAV, "/app/academico/horarios/g1")).toBe("timetables");
  });
});
