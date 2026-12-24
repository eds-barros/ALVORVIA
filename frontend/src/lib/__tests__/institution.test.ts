import { describe, expect, it } from "vitest";

import {
  eventKindLabel,
  formatParameterValue,
  levelLabel,
  parameterOrigin,
  parseParameterInput,
  periodStatus,
  periodTransitions,
  unitLevels,
  weekdaysLabel,
} from "@/lib/institution";
import { accessContext, BACKOFFICE_NAV, visibleNavItems } from "@/lib/navigation";

describe("núcleo da instituição", () => {
  it("rótulos e situações", () => {
    expect(levelLabel("higher")).toBe("Educação superior");
    expect(eventKindLabel("extra_school_day")).toBe("Dia letivo extra");
    expect(eventKindLabel("desconhecido")).toBe("desconhecido");
    expect(periodStatus("in_progress")).toEqual({ label: "Em andamento", tone: "success" });
    expect(periodStatus("x").tone).toBe("neutral");
    expect(parameterOrigin("unit").label).toBe("Unidade");
  });

  it("níveis ofertados e dias da semana", () => {
    expect(unitLevels({ offers_basic: true, offers_higher: true })).toBe("Básica e superior");
    expect(unitLevels({ offers_basic: false, offers_higher: true })).toBe("Superior");
    expect(unitLevels({ offers_basic: false, offers_higher: false })).toBe("—");
    expect(weekdaysLabel([1, 2, 3, 4, 5, 6])).toBe("Seg, Ter, Qua, Qui, Sex, Sáb");
  });

  it("transições: reabrir só com permissão (RN-NUC-004)", () => {
    expect(periodTransitions("planned", false)).toEqual([
      { target: "in_progress", label: "Iniciar período", reopen: false },
    ]);
    expect(periodTransitions("in_progress", false)[0]?.target).toBe("closed");
    expect(periodTransitions("closed", false)).toEqual([]);
    expect(periodTransitions("closed", true)[0]?.reopen).toBe(true);
  });

  it("valores de parâmetro: exibição e conversão por tipo", () => {
    const decimal = { type: "decimal", nullable: false };
    const int = { type: "int", nullable: true };
    expect(formatParameterValue(decimal, "75.5")).toBe("75,5");
    expect(formatParameterValue(int, null)).toBe("Não definido");
    expect(formatParameterValue({ type: "bool", nullable: false }, true)).toBe("Sim");
    expect(parseParameterInput(decimal, "80,5")).toBe("80.5");
    expect(parseParameterInput(decimal, "abc")).toBeUndefined();
    expect(parseParameterInput(decimal, "")).toBeUndefined();
    expect(parseParameterInput(int, "")).toBeNull();
    expect(parseParameterInput(int, "200")).toBe(200);
    expect(parseParameterInput(int, "2.5")).toBeUndefined();
    expect(parseParameterInput({ type: "bool", nullable: false }, "true")).toBe(true);
    expect(parseParameterInput({ type: "str", nullable: false }, " {seq} ")).toBe("{seq}");
  });

  it("menu: itens do núcleo seguem as permissões do catálogo", () => {
    const teacher = visibleNavItems(BACKOFFICE_NAV, accessContext(["institution.calendar.view"]));
    expect(teacher.map((i) => i.id)).toEqual(["home", "calendar", "periods"]);
    const director = visibleNavItems(
      BACKOFFICE_NAV,
      accessContext([
        "institution.unit.view",
        "institution.calendar.view",
        "institution.parameter.view",
      ]),
    );
    expect(director.map((i) => i.id)).toEqual([
      "home",
      "calendar",
      "units",
      "periods",
      "parameters",
    ]);
  });
});
