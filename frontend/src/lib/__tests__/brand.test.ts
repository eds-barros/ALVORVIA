import { describe, expect, it } from "vitest";

import {
  brandCss,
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

describe("brandCss", () => {
  it("gera variáveis para cor válida", () => {
    expect(brandCss("#047857")).toBe(
      ":root{--brand-primary:#047857;--brand-primary-foreground:#ffffff;}",
    );
  });

  it("nunca injeta valor arbitrário: cai na marca padrão", () => {
    const css = brandCss("red;}body{display:none");
    expect(css).toContain("--brand-primary:#1d4ed8");
    expect(css).not.toContain("display");
  });

  it("sem cor usa a marca padrão", () => {
    expect(brandCss(null)).toContain("--brand-primary:#1d4ed8");
  });
});
