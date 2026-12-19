import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { CalendarEvents } from "@/components/institution/calendar-events";
import { ParameterTable } from "@/components/institution/parameters";
import {
  GradingPeriods,
  PeriodFormDialog,
  PeriodStatusActions,
} from "@/components/institution/periods";
import { UnitForm } from "@/components/institution/unit-form";
import { axeViolations, formatViolations } from "@/test/axe";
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

const UNIT_OPTION = {
  id: "u1",
  code: "C",
  name: "Centro",
  offers_basic: true,
  offers_higher: false,
};

const UNIT = {
  id: "u1",
  code: "CENTRO",
  name: "Centro",
  kind: "school" as const,
  offers_basic: true,
  offers_higher: false,
  parent_id: null,
  cnpj: "",
  inep_code: "",
  emec_code: "",
  timezone: "America/Sao_Paulo",
  postal_code: "",
  street: "",
  number: "",
  complement: "",
  district: "",
  city_ibge_code: "",
  city_name: "",
  state: "",
  phone: "",
  email: "",
  is_active: true,
  created_at: "2027-01-01T00:00:00Z",
  updated_at: "2027-01-01T00:00:00Z",
};

const PERIOD = {
  id: "p1",
  unit_id: "u1",
  unit_name: "Centro",
  education_level: "basic" as const,
  kind: "annual" as const,
  name: "2027",
  year: 2027,
  sequence: 1,
  start_date: "2027-02-01",
  end_date: "2027-12-15",
  status: "planned" as const,
  school_weekdays: [1, 2, 3, 4, 5],
  grading_periods: [],
};

describe("unidade", () => {
  it("cadastra e volta à lista; sem violações de acessibilidade", async () => {
    stubFetch(() => jsonResponse(UNIT, 201));
    const { container } = render(<UnitForm parents={[{ id: "u9", name: "Campus" }]} />);
    expect(formatViolations(await axeViolations(container))).toBe("");
    await userEvent.type(screen.getByLabelText("Código"), "centro");
    await userEvent.type(screen.getByLabelText("Nome"), "Centro");
    await userEvent.selectOptions(screen.getByLabelText("Vinculada a (opcional)"), "u9");
    await userEvent.click(screen.getByRole("button", { name: "Cadastrar unidade" }));
    await vi.waitFor(() => expect(routerMock.push).toHaveBeenCalledWith("/app/unidades"));
    expect(calls[0]).toMatchObject({
      url: "/api/bff/institution/units",
      method: "POST",
      body: { code: "centro", offers_basic: true, parent_id: "u9", is_active: true },
    });
  });

  it("edição: erros por campo e geral", async () => {
    stubFetch(() =>
      problem(422, "unit_level_in_use", "Dados inválidos.", {
        offers_basic: ["A unidade possui períodos letivos deste nível."],
      }),
    );
    render(<UnitForm initial={UNIT} parents={[{ id: "u1", name: "Centro" }]} />);
    expect(screen.queryByRole("option", { name: "Centro" })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Salvar alterações" }));
    expect(
      await screen.findByText("A unidade possui períodos letivos deste nível."),
    ).toBeInTheDocument();
    expect(calls[0]).toMatchObject({ url: "/api/bff/institution/units/u1", method: "PUT" });

    stubFetch(() => problem(409, "unit_code_conflict", "Já existe uma unidade com este código."));
    await userEvent.click(screen.getByRole("button", { name: "Salvar alterações" }));
    expect(await screen.findByText("Já existe uma unidade com este código.")).toBeInTheDocument();
  });
});

describe("período letivo", () => {
  it("cadastra e abre o detalhe", async () => {
    stubFetch(() => jsonResponse(PERIOD, 201));
    render(<PeriodFormDialog units={[UNIT_OPTION]} />);
    await userEvent.click(screen.getByRole("button", { name: "Novo período" }));
    const dialog = screen.getByRole("dialog");
    await userEvent.type(within(dialog).getByLabelText("Nome"), "2027");
    await userEvent.type(within(dialog).getByLabelText("Início"), "2027-02-01");
    await userEvent.type(within(dialog).getByLabelText("Fim"), "2027-12-15");
    await userEvent.click(within(dialog).getByRole("checkbox", { name: "Sábado" }));
    await userEvent.click(within(dialog).getByRole("button", { name: "Cadastrar período" }));
    await vi.waitFor(() => expect(routerMock.push).toHaveBeenCalledWith("/app/periodos/p1"));
    expect(calls[0]?.body).toMatchObject({
      unit_id: "u1",
      education_level: "basic",
      school_weekdays: [1, 2, 3, 4, 5, 6],
    });
  });

  it("sem unidades, o cadastro fica indisponível", () => {
    render(<PeriodFormDialog units={[]} />);
    expect(screen.getByRole("button", { name: "Novo período" })).toBeDisabled();
  });

  it("edição mantém unidade e nível e mostra sobreposição", async () => {
    stubFetch(() =>
      problem(
        409,
        "period_overlap",
        "Já existe período deste nível com datas sobrepostas nesta unidade.",
      ),
    );
    render(<PeriodFormDialog units={[UNIT_OPTION]} initial={PERIOD} />);
    await userEvent.click(screen.getByRole("button", { name: "Editar período" }));
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).queryByLabelText("Unidade")).not.toBeInTheDocument();
    await userEvent.click(within(dialog).getByRole("button", { name: "Salvar" }));
    expect(await within(dialog).findByText(/Já existe período/)).toBeInTheDocument();
    expect(calls[0]).toMatchObject({
      url: "/api/bff/institution/periods/p1",
      method: "PUT",
      body: { unit_id: "u1", education_level: "basic" },
    });
    await userEvent.click(within(dialog).getByRole("button", { name: "Cancelar" }));
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("iniciar: erro de conflito aparece após a confirmação", async () => {
    stubFetch(() => problem(409, "period_already_in_progress", "Já há um período em andamento."));
    render(<PeriodStatusActions periodId="p1" status="planned" canReopen={false} />);
    await userEvent.click(screen.getByRole("button", { name: "Iniciar período" }));
    await userEvent.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Iniciar período" }),
    );
    expect(await screen.findAllByText("Já há um período em andamento.")).not.toHaveLength(0);
  });

  it("reabrir: cancelar descarta a justificativa", async () => {
    render(<PeriodStatusActions periodId="p1" status="closed" canReopen />);
    await userEvent.click(screen.getByRole("button", { name: "Reabrir período" }));
    await userEvent.type(screen.getByLabelText("Justificativa"), "texto");
    await userEvent.click(screen.getByRole("button", { name: "Cancelar" }));
    await userEvent.click(screen.getByRole("button", { name: "Reabrir período" }));
    expect(screen.getByLabelText("Justificativa")).toHaveValue("");
  });
});

describe("etapas", () => {
  it("cria com a próxima ordem e edita", async () => {
    stubFetch(() => jsonResponse({}, 201));
    const item = {
      id: "g1",
      sequence: 1,
      name: "1º bimestre",
      start_date: "2027-02-01",
      end_date: "2027-04-15",
      entry_deadline: "2027-04-20",
      status: "open" as const,
      is_final_assessment: false,
    };
    render(<GradingPeriods periodId="p1" items={[item]} canManage />);
    await userEvent.click(screen.getByRole("button", { name: "Nova etapa" }));
    let dialog = screen.getByRole("dialog");
    expect(within(dialog).getByLabelText("Ordem")).toHaveValue(2);
    await userEvent.type(within(dialog).getByLabelText("Nome"), "2º bimestre");
    await userEvent.click(within(dialog).getByRole("button", { name: "Salvar etapa" }));
    await vi.waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(calls[0]).toMatchObject({
      url: "/api/bff/institution/periods/p1/grading-periods",
      method: "POST",
    });

    stubFetch(() =>
      problem(422, "grading_period_outside", "Fora do período.", {
        end_date: ["A etapa deve estar dentro do período letivo."],
      }),
    );
    await userEvent.click(screen.getByRole("button", { name: "Editar 1º bimestre" }));
    dialog = screen.getByRole("dialog");
    await userEvent.click(within(dialog).getByRole("button", { name: "Salvar etapa" }));
    expect(
      await within(dialog).findByText("A etapa deve estar dentro do período letivo."),
    ).toBeInTheDocument();
    expect(calls[0]).toMatchObject({
      url: "/api/bff/institution/grading-periods/g1",
      method: "PUT",
    });
    await userEvent.click(within(dialog).getByRole("button", { name: "Cancelar" }));
  });

  it("erro ao remover aparece na seção", async () => {
    stubFetch(() => problem(422, "period_closed", "Período encerrado não aceita alterações."));
    const item = {
      id: "g1",
      sequence: 1,
      name: "Etapa",
      start_date: "2027-02-01",
      end_date: "2027-02-10",
      entry_deadline: "2027-02-10",
      status: "closed" as const,
      is_final_assessment: true,
    };
    render(<GradingPeriods periodId="p1" items={[item]} canManage />);
    expect(screen.getByText("Recuperação final/exame")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Remover Etapa" }));
    await userEvent.click(screen.getByRole("button", { name: "Remover etapa" }));
    expect(await screen.findByText("Período encerrado não aceita alterações.")).toBeInTheDocument();
  });
});

const EVENT = {
  id: "e1",
  unit_id: "u1",
  academic_period_id: "p1",
  kind: "extra_school_day" as const,
  title: "Sábado letivo",
  description: "",
  start_date: "2027-02-13",
  end_date: "2027-02-13",
  suspends_classes: false,
  counts_as_school_day: true,
  is_public: false,
};

describe("calendário", () => {
  it("edita mantendo o período, remove e mostra erros", async () => {
    stubFetch(() =>
      problem(422, "period_closed", "O evento altera dias letivos de período encerrado."),
    );
    render(<CalendarEvents units={[UNIT_OPTION]} canManage defaultUnitId="u1" events={[EVENT]} />);
    expect(screen.getByText("Conta como letivo")).toBeInTheDocument();
    expect(screen.getByText("Uso interno")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Editar Sábado letivo" }));
    const dialog = screen.getByRole("dialog");
    await userEvent.click(within(dialog).getByRole("button", { name: "Salvar evento" }));
    expect(await within(dialog).findByText(/período encerrado/)).toBeInTheDocument();
    expect(calls[0]).toMatchObject({ method: "PUT", body: { academic_period_id: "p1" } });
    await userEvent.click(within(dialog).getByRole("button", { name: "Cancelar" }));

    await userEvent.click(screen.getByRole("button", { name: "Remover Sábado letivo" }));
    await userEvent.click(screen.getByRole("button", { name: "Remover evento" }));
    expect(await screen.findByText("Não foi possível remover")).toBeInTheDocument();
  });

  it("vazio e somente leitura", () => {
    render(
      <CalendarEvents units={[UNIT_OPTION]} canManage={false} defaultUnitId="u1" events={[]} />,
    );
    expect(screen.getByText("Nenhum evento no intervalo.")).toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });

  it("remove com sucesso", async () => {
    stubFetch(() => new Response(null, { status: 204 }));
    render(
      <CalendarEvents
        units={[UNIT_OPTION]}
        canManage
        defaultUnitId="u1"
        events={[{ ...EVENT, kind: "event", counts_as_school_day: false }]}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Remover Sábado letivo" }));
    await userEvent.click(screen.getByRole("button", { name: "Remover evento" }));
    await vi.waitFor(() => expect(routerMock.refresh).toHaveBeenCalled());
  });
});

describe("parâmetros na instituição", () => {
  const base = {
    code: "calendar.higher_min_school_days",
    name: "Mínimo superior",
    description: "",
    type: "int",
    group: "calendar",
    nullable: true,
    unit_scope: true,
    min_value: null,
    max_value: null,
    pending_validation: "",
    default: null,
    value: null,
    origin: "default" as const,
    institution_value: null,
    has_institution_value: false,
    unit_value: null,
    has_unit_value: false,
  };

  it("valor vazio em parâmetro opcional envia nulo; erro da API aparece", async () => {
    stubFetch(() =>
      problem(403, "permission_denied", "Você não tem permissão para esta operação."),
    );
    render(
      <ParameterTable
        parameters={[base]}
        unitId={null}
        scopeLabel="toda a instituição"
        canManage
      />,
    );
    expect(screen.getByText("Não definido")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Alterar Mínimo superior" }));
    expect(screen.queryByRole("button", { name: "Restaurar o padrão" })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Salvar" }));
    expect(
      await screen.findByText("Você não tem permissão para esta operação."),
    ).toBeInTheDocument();
    expect(calls[0]?.body).toEqual({ unit_id: null, value: null });
    await userEvent.click(screen.getByRole("button", { name: "Cancelar" }));
  });

  it("booleano, restaurar padrão e filtro de escopo da unidade", async () => {
    stubFetch();
    const flag = {
      ...base,
      code: "x.flag",
      name: "Flag",
      type: "bool",
      nullable: false,
      value: true,
      origin: "institution" as const,
      institution_value: true,
      has_institution_value: true,
    };
    const institutionOnly = { ...base, code: "y.only", name: "Só instituição", unit_scope: false };
    const { rerender } = render(
      <ParameterTable
        parameters={[flag, institutionOnly]}
        unitId={null}
        scopeLabel="toda a instituição"
        canManage
      />,
    );
    expect(screen.getByText("Sim")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Alterar Flag" }));
    await userEvent.selectOptions(screen.getByLabelText("Valor"), "false");
    await userEvent.click(screen.getByRole("button", { name: "Restaurar o padrão" }));
    await vi.waitFor(() => expect(routerMock.refresh).toHaveBeenCalled());
    expect(calls[0]).toMatchObject({
      url: "/api/bff/institution/parameters/x.flag",
      method: "DELETE",
    });
    rerender(
      <ParameterTable
        parameters={[flag, institutionOnly]}
        unitId="u1"
        scopeLabel="a unidade"
        canManage={false}
      />,
    );
    expect(screen.queryByText("Só instituição")).not.toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });
});
