import { readFileSync } from "node:fs";

import { describe, expect, it } from "vitest";

import { BRAND_PRESETS, brandVars, contrastRatio, parseHexColor, type Rgb } from "@/lib/brand";
import { type ColorRole, materialPalette } from "@/lib/material";

const css = readFileSync("src/styles/globals.css", "utf8");
const ratio = (a: string, b: string) =>
  contrastRatio(parseHexColor(a) as Rgb, parseHexColor(b) as Rgb);

/** Valores fixos (`--nome: #hex`) do primeiro bloco que começa em `selector`. */
function fixed(selector: string): Record<string, string> {
  const start = css.indexOf(selector);
  const block = css.slice(start, css.indexOf("\n}", start));
  return Object.fromEntries(
    [...block.matchAll(/--([\w-]+): (#[0-9a-f]{6});/g)].map((m) => [m[1], m[2]]),
  );
}

const TEXT_PAIRS: [ColorRole, ColorRole][] = [
  ["on-primary", "primary"],
  ["on-primary-container", "primary-container"],
  ["on-secondary-container", "secondary-container"],
  ["on-surface", "surface-container-highest"],
  ["on-surface-variant", "surface-container-highest"],
  ["primary", "surface"],
  ["primary", "surface-container-highest"],
];
const STATES = ["success", "warning", "danger", "info"];
const CHARTS = ["chart-good", "chart-blue", "chart-amber", "chart-red"];
const COLORS = [...BRAND_PRESETS.map((p) => p.color), "#ffffff", "#000000", "#facc15"];

describe.each([
  ["claro", false, fixed(":root {")],
  ["escuro", true, fixed('[data-theme="dark"] {')],
] as const)("tema %s", (_name, dark, tokens) => {
  it.each(COLORS)("cor %s mantém o contraste mínimo", (color) => {
    const p = materialPalette(color, dark);
    const low: string[] = [];
    const check = (name: string, a: string, b: string, min: number) => {
      const value = ratio(a, b);
      if (value < min) low.push(`${name}: ${value.toFixed(2)}`);
    };
    for (const [text, back] of TEXT_PAIRS) check(`${text}/${back}`, p[text], p[back], 4.5);
    check("outline/surface", p.outline, p.surface, 3);
    for (const state of STATES) {
      const text = tokens[state] ?? "";
      check(state, text, p["surface-container-high"], 4.5);
      check(`${state}/surface`, text, tokens[`${state}-surface`] ?? "", 4.5);
      check(`texto/${state}`, p["on-surface"], tokens[`${state}-surface`] ?? "", 4.5);
    }
    check("danger-solid", tokens["on-danger-solid"] ?? "", tokens["danger-solid"] ?? "", 4.5);
    for (const chart of CHARTS) check(chart, tokens[chart] ?? "", p["surface-container-low"], 3);
    expect(low).toEqual([]);
  });
});

it("a cor escolhida pela escola aparece sem alteração na paleta", () => {
  for (const { color } of BRAND_PRESETS) {
    expect(materialPalette(color, false)["primary-container"]).toBe(color);
  }
});

it("os dois blocos do tema escuro têm os mesmos valores", () => {
  const media = css.slice(css.indexOf("@media (prefers-color-scheme: dark)"));
  const list = (text: string) =>
    [...text.slice(0, text.indexOf("color-scheme: dark;")).matchAll(/--[\w-]+: [^;]+;/g)].map(
      (m) => m[0],
    );
  expect(list(media)).toEqual(list(css.slice(css.indexOf('[data-theme="dark"] {'))));
});

it("grava as duas paletas no <html>", () => {
  const vars = brandVars("#047857");
  expect(vars["--md-light-primary"]).toMatch(/^#[0-9a-f]{6}$/);
  expect(vars["--md-dark-primary"]).not.toBe(vars["--md-light-primary"]);
});
