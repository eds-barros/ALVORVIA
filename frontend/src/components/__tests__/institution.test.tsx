import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { CalendarEvents, eventBody } from "@/components/institution/calendar-events";
import { ParameterTable } from "@/components/institution/parameters";
import {
  GradingPeriods,
  gradingBody,
  periodBody,
  PeriodStatusActions,
} from "@/components/institution/periods";
import { unitBody } from "@/components/institution/unit-form";
import { jsonResponse } from "@/test/jwt";
import { routerMock } from "@/test/mocks/next-navigation";

const calls: { url: string; method: string; body: unknown }[] = [];

function stubFetch(handler: (url: string, method: string) => Response = () => jsonResponse({})) {
  calls.length = 0;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      const method = init?.method ?? "GET";
      calls.push({ url, method, body: init?.body ? JSON.parse(String(init.body)) : undefined });
      return handler(url, method);
    }),
  );
}

beforeEach(() => {
  vi.spyOn(routerMock, "refresh");
  vi.spyOn(routerMock, "push");
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function form(entries: Array<[string, string]>): FormData {
  const data = new FormData();
  for (const [key, value] of entries) data.append(key, value);
  return data;
}

describe("corpos dos formulários", () => {
  it("unidade: caixas de seleção, vínculo vazio e fuso padrão", () => {
    const body = unitBody(
      form([
        ["code", " c1 "],
        ["name", "Centro"],
        ["kind", "school"],
        ["offers_basic", "on"],
      ]),
    );
    expect(body).toMatchObject({
      code: "c1",
      offers_basic: true,
      offers_higher: false,
      is_active: false,
      parent_id: null,
      timezone: "America/Sao_Paulo",
    });
  });

  it("período, etapa e evento", () => {
    const period = periodBody(
      form([
        ["unit_id", "u"],
        ["name", "2027"],
        ["year", "2027"],
        ["start_date", "2027-02-01"],
        ["end_date", "2027-12-15"],
        ["school_weekdays", "1"],
        ["school_weekdays", "6"],
      ]),
    );
    expect(period).toMatchObject({ year: 2027, sequence: 1, school_weekdays: [1, 6] });
    expect(gradingBody(form([["is_final_assessment", "on"]]))).toMatchObject({
      is_final_assessment: true,
      status: "open",
    });
    expect(
      eventBody(
        form([
          ["start_date", "2027-03-01"],
          ["title", " Feira "],
        ]),
      ),
    ).toMatchObject({
      title: "Feira",
      end_date: "2027-03-01",
      is_public: false,
    });
  });
});

describe("situação do período (RN-NUC-004)", () => {
  it("encerrar pede confirmação com a consequência", async () => {
    stubFetch();
    render(<PeriodStatusActions periodId="p1" status="in_progress" canReopen={false} />);
    await userEvent.click(screen.getByRole("button", { name: "Encerrar período" }));
    const dialog = screen.getByRole("alertdialog");
    expect(dialog).toHaveAccessibleDescription(/Reabrir depende da Direção/);
    await userEvent.click(within(dialog).getByRole("button", { name: "Encerrar período" }));
    await vi.waitFor(() => expect(routerMock.refresh).toHaveBeenCalled());
    expect(calls[0]).toEqual({
      url: "/api/bff/institution/periods/p1/status",
      method: "POST",
      body: { status: "closed", reason: "" },
    });
  });

  it("reabrir exige justificativa e mostra o erro do campo", async () => {
    stubFetch(() =>
      jsonResponse(
        {
          type: "about:blank",
          title: "Erro",
          status: 422,
          code: "validation_error",
          detail: "Dados inválidos.",
          errors: { reason: ["Informe a justificativa (mínimo 10 caracteres)."] },
        },
        422,
      ),
    );
    render(<PeriodStatusActions periodId="p1" status="closed" canReopen />);
    await userEvent.click(screen.getByRole("button", { name: "Reabrir período" }));
    const dialog = screen.getByRole("dialog");
    await userEvent.type(within(dialog).getByLabelText("Justificativa"), "curta");
    await userEvent.click(within(dialog).getByRole("button", { name: "Reabrir período" }));
    expect(await within(dialog).findByText(/mínimo 10 caracteres\)\./)).toBeInTheDocument();
    expect(calls[0]?.body).toEqual({ status: "in_progress", reason: "curta" });
  });

  it("sem permissão de reabrir, período encerrado não tem ações", () => {
    render(<PeriodStatusActions periodId="p1" status="closed" canReopen={false} />);
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });
});

const GRADING = {
  id: "g1",
  sequence: 1,
  name: "1º bimestre",
  start_date: "2027-02-01",
  end_date: "2027-04-15",
  entry_deadline: "2027-04-20",
  status: "open" as const,
  is_final_assessment: false,
};

describe("etapas avaliativas", () => {
  it("remove após confirmação", async () => {
    stubFetch(() => new Response(null, { status: 204 }));
    render(<GradingPeriods periodId="p1" items={[GRADING]} canManage />);
    await userEvent.click(screen.getByRole("button", { name: "Remover 1º bimestre" }));
    await userEvent.click(screen.getByRole("button", { name: "Remover etapa" }));
    await vi.waitFor(() => expect(routerMock.refresh).toHaveBeenCalled());
    expect(calls[0]).toMatchObject({
      url: "/api/bff/institution/grading-periods/g1",
      method: "DELETE",
    });
  });

  it("somente leitura: sem ações", () => {
    render(<GradingPeriods periodId="p1" items={[GRADING]} canManage={false} />);
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
    expect(
      screen.getByRole("table", { name: "Etapas avaliativas do período" }),
    ).toBeInTheDocument();
  });
});

describe("calendário", () => {
  it("mostra o efeito no cômputo e cria evento", async () => {
    stubFetch(() => jsonResponse({}, 201));
    const unit = { id: "u1", code: "C", name: "Centro", offers_basic: true, offers_higher: false };
    render(
      <CalendarEvents
        units={[unit]}
        canManage
        defaultUnitId="u1"
        events={[
          {
            id: "e1",
            unit_id: "u1",
            academic_period_id: null,
            kind: "holiday",
            title: "Carnaval",
            description: "",
            start_date: "2027-02-08",
            end_date: "2027-02-09",
            suspends_classes: true,
            counts_as_school_day: false,
            is_public: true,
          },
        ]}
      />,
    );
    expect(screen.getByText("Suspende aulas")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Novo evento" }));
    const dialog = screen.getByRole("dialog");
    await userEvent.type(within(dialog).getByLabelText("Título"), "Tiradentes");
    await userEvent.type(within(dialog).getByLabelText("Primeiro dia"), "2027-04-21");
    await userEvent.click(within(dialog).getByRole("button", { name: "Salvar evento" }));
    await vi.waitFor(() => expect(routerMock.refresh).toHaveBeenCalled());
    expect(calls[0]).toMatchObject({
      url: "/api/bff/institution/events",
      method: "POST",
      body: { unit_id: "u1", kind: "holiday", title: "Tiradentes", end_date: "2027-04-21" },
    });
  });
});

const PARAMETER = {
  code: "academic.min_attendance_pct",
  name: "Frequência mínima para aprovação (%)",
  description: "Percentual mínimo de presença.",
  type: "decimal",
  group: "academic",
  nullable: false,
  unit_scope: true,
  min_value: "0",
  max_value: "100",
  pending_validation: "LDB, art. 24, VI.",
  default: "75",
  value: "80",
  origin: "unit" as const,
  institution_value: "75",
  has_institution_value: true,
  unit_value: "80",
  has_unit_value: true,
};

describe("parâmetros (HU-NUC-004)", () => {
  it("mostra valor, origem e marcação A VALIDAR; valida o tipo antes de enviar", async () => {
    stubFetch();
    render(
      <ParameterTable
        parameters={[PARAMETER]}
        unitId="u1"
        scopeLabel="a unidade Centro"
        canManage
      />,
    );
    expect(screen.getByText("80")).toBeInTheDocument();
    expect(screen.getByText("Unidade")).toBeInTheDocument();
    expect(screen.getByText(/A VALIDAR: LDB/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Alterar Frequência/ }));
    const dialog = screen.getByRole("dialog");
    const input = within(dialog).getByLabelText("Valor");
    await userEvent.clear(input);
    await userEvent.type(input, "abc");
    await userEvent.click(within(dialog).getByRole("button", { name: "Salvar" }));
    expect(
      await within(dialog).findByText("Valor inválido para o tipo do parâmetro."),
    ).toBeInTheDocument();
    expect(calls).toHaveLength(0);
    await userEvent.clear(input);
    await userEvent.type(input, "82,5");
    await userEvent.click(within(dialog).getByRole("button", { name: "Salvar" }));
    await vi.waitFor(() => expect(routerMock.refresh).toHaveBeenCalled());
    expect(calls[0]).toEqual({
      url: "/api/bff/institution/parameters/academic.min_attendance_pct",
      method: "PUT",
      body: { unit_id: "u1", value: "82.5" },
    });
  });

  it("volta a usar o valor da instituição", async () => {
    stubFetch();
    render(
      <ParameterTable
        parameters={[PARAMETER]}
        unitId="u1"
        scopeLabel="a unidade Centro"
        canManage
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: /Alterar Frequência/ }));
    await userEvent.click(screen.getByRole("button", { name: "Usar o valor da instituição" }));
    await vi.waitFor(() => expect(routerMock.refresh).toHaveBeenCalled());
    expect(calls[0]).toMatchObject({
      url: "/api/bff/institution/parameters/academic.min_attendance_pct?unit_id=u1",
      method: "DELETE",
    });
  });
});
