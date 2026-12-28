import { describe, expect, it } from "vitest";

import {
  BRAND_PRESETS,
  brandVars,
  contrastRatio,
  DARK_FOREGROUND,
  evaluateBrandColor,
  LIGHT_FOREGROUND,
  MIN_TEXT_CONTRAST,
  parseHexColor,
  suggestDarker,
  type Rgb,
} from "@/lib/brand";

describe("parseHexColor", () => {
  it("aceita #rgb e #rrggbb", () => {
    expect(parseHexColor("#fff")).toEqual([255, 255, 255]);
    expect(parseHexColor("#1D4ED8")).toEqual([29, 78, 216]);
  });

  it.each(["fff", "#ffff", "#gggggg", "red", "url(x)", "#fff;}body{"])("recusa %s", (value) => {
    expect(parseHexColor(value)).toBeNull();
  });
});

describe("contrastRatio", () => {
  it("preto e branco = 21:1", () => {
    expect(contrastRatio([0, 0, 0], [255, 255, 255])).toBeCloseTo(21, 5);
  });

  it("é simétrico", () => {
    const a: Rgb = [29, 78, 216];
    const b: Rgb = [255, 255, 255];
    expect(contrastRatio(a, b)).toBeCloseTo(contrastRatio(b, a), 10);
  });
});

describe("evaluateBrandColor", () => {
  it("cor escura recebe texto branco", () => {
    const result = evaluateBrandColor("#1d4ed8");
    expect(result).toMatchObject({ ok: true, foreground: LIGHT_FOREGROUND });
    if (result.ok) expect(result.ratio).toBeGreaterThanOrEqual(MIN_TEXT_CONTRAST);
  });

  it("cor clara recebe texto escuro", () => {
    expect(evaluateBrandColor("#facc15")).toMatchObject({ ok: true, foreground: DARK_FOREGROUND });
  });

  it("cor intermediária é recusada com sugestão que passa no contraste", () => {
    const result = evaluateBrandColor("#808080");
    expect(result).toMatchObject({ ok: false, reason: "insufficient_contrast" });
    if (!result.ok && result.reason === "insufficient_contrast") {
      const suggestion = parseHexColor(result.suggestion) as Rgb;
      expect(contrastRatio(suggestion, [255, 255, 255])).toBeGreaterThanOrEqual(MIN_TEXT_CONTRAST);
    }
  });

  it("valor que não é cor é recusado", () => {
    expect(evaluateBrandColor("javascript:alert(1)")).toEqual({
      ok: false,
      reason: "invalid_color",
    });
  });

  it("suggestDarker mantém cor que já passa", () => {
    expect(suggestDarker([0, 0, 0])).toBe("#000000");
  });
});

describe("brandVars", () => {
  const primary = (value: string | null) => brandVars(value)["--brand-primary"];

  it("usa a cor válida", () => {
    expect(brandVars("#047857")).toMatchObject({
      "--brand-primary": "#047857",
      "--brand-primary-foreground": "#ffffff",
    });
  });

  it("sem cor, ou com texto que não é cor, usa a marca padrão", () => {
    expect(primary(null)).toBe("#1f5b4a");
    expect(primary("red;}body{display:none")).toBe("#1f5b4a");
  });

  it("escurece a cor em que nenhum texto fica legível", () => {
    expect(primary("#808080")).not.toBe("#808080");
    expect(evaluateBrandColor(primary("#808080") as string).ok).toBe(true);
  });

  it.each(BRAND_PRESETS)("cor pronta $name é legível sem ajuste", ({ color }) => {
    expect(primary(color)).toBe(color);
  });
});
