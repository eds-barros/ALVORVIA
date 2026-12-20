import { describe, expect, it } from "vitest";

import {
  assessmentLabel,
  componentKindLabel,
  curriculumStatus,
  degreeLabel,
  formatCredits,
  formatHours,
  modalityLabel,
  optionalDecimal,
  optionalNumber,
  parseList,
  programKindLabel,
  requisiteKindLabel,
  roomKindLabel,
  stageLabel,
} from "@/lib/curriculum";

describe("curriculum labels", () => {
  it("translates choices and keeps unknown values", () => {
    expect(stageLabel("high_school")).toBe("Ensino Médio");
    expect(degreeLabel("bachelor")).toBe("Bacharelado");
    expect(modalityLabel("hybrid")).toBe("Híbrido");
    expect(componentKindLabel("elective")).toBe("Eletiva");
    expect(assessmentLabel("concept")).toBe("Conceito");
    expect(requisiteKindLabel("corequisite")).toBe("Correquisito");
    expect(roomKindLabel("lab")).toBe("Laboratório");
    expect(roomKindLabel("x")).toBe("x");
    expect(curriculumStatus("active")).toEqual({ label: "Vigente", tone: "success" });
    expect(curriculumStatus("x")).toEqual({ label: "x", tone: "neutral" });
  });

  it("uses stage for basic and degree for higher", () => {
    expect(
      programKindLabel({ education_level: "basic", stage: "early_childhood", degree_type: "" }),
    ).toBe("Educação Infantil");
    expect(
      programKindLabel({ education_level: "higher", stage: "", degree_type: "technologist" }),
    ).toBe("Tecnólogo");
  });
});

describe("curriculum formatting", () => {
  it("formats hours and credits in pt-BR", () => {
    expect(formatHours("160.00")).toBe("160 h");
    expect(formatHours("12.50")).toBe("12,5 h");
    expect(formatHours("1600.00")).toBe("1.600 h");
    expect(formatHours(null)).toBe("—");
    expect(formatCredits("4.00")).toBe("4");
    expect(formatCredits("")).toBe("—");
    expect(formatCredits(undefined)).toBe("—");
  });

  it("parses lists and optional numbers", () => {
    expect(parseList(" projetor, , lousa,projetor ")).toEqual(["projetor", "lousa"]);
    expect(optionalNumber("")).toBeNull();
    expect(optionalNumber(null)).toBeNull();
    expect(optionalNumber(" 6 ")).toBe(6);
    expect(optionalDecimal("12,5")).toBe("12.5");
    expect(optionalDecimal(" ")).toBeNull();
  });
});
