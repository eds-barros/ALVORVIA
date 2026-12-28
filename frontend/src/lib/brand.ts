import { materialVars } from "./material";

/**
 * Marca por tenant (design system §3.1, HU-PLT-004).
 *
 * O tenant escolhe uma cor primária; o sistema escolhe o texto sobre ela (branco ou quase
 * preto) garantindo contraste mínimo de 4,5:1 (WCAG 2.1 AA). Se nenhuma opção atinge o
 * mínimo, a cor é recusada e uma variante mais escura é sugerida.
 */
export const MIN_TEXT_CONTRAST = 4.5;
export const LIGHT_FOREGROUND = "#ffffff";
export const DARK_FOREGROUND = "#111827";

const HEX_COLOR = /^#(?:[0-9a-f]{3}|[0-9a-f]{6})$/i;

export type Rgb = readonly [number, number, number];

export function parseHexColor(value: string): Rgb | null {
  if (!HEX_COLOR.test(value)) return null;
  let hex = value.slice(1);
  if (hex.length === 3) hex = [...hex].map((c) => c + c).join("");
  return [0, 2, 4].map((i) => Number.parseInt(hex.slice(i, i + 2), 16)) as unknown as Rgb;
}

export function toHex([r, g, b]: Rgb): string {
  return `#${[r, g, b].map((c) => Math.round(c).toString(16).padStart(2, "0")).join("")}`;
}

/** Luminância relativa (WCAG 2.1, definição 1.4.3). */
export function relativeLuminance([r, g, b]: Rgb): number {
  const channel = (c: number): number => {
    const s = c / 255;
    return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * channel(r) + 0.7152 * channel(g) + 0.0722 * channel(b);
}

export function contrastRatio(a: Rgb, b: Rgb): number {
  const [l1, l2] = [relativeLuminance(a), relativeLuminance(b)].sort((x, y) => y - x) as [
    number,
    number,
  ];
  return (l1 + 0.05) / (l2 + 0.05);
}

export type BrandEvaluation =
  | { ok: true; primary: string; foreground: string; ratio: number }
  | { ok: false; reason: "invalid_color" }
  | { ok: false; reason: "insufficient_contrast"; suggestion: string };

/** Escurece a cor em passos de 5% até o texto branco atingir o contraste mínimo. */
export function suggestDarker(color: Rgb): string {
  const white = parseHexColor(LIGHT_FOREGROUND) as Rgb;
  let current: Rgb = color;
  for (let step = 0; step < 40; step += 1) {
    if (contrastRatio(current, white) >= MIN_TEXT_CONTRAST) return toHex(current);
    current = current.map((c) => c * 0.95) as unknown as Rgb;
  }
  return toHex(current);
}

export function evaluateBrandColor(value: string): BrandEvaluation {
  const color = parseHexColor(value);
  if (!color) return { ok: false, reason: "invalid_color" };
  const candidates = [LIGHT_FOREGROUND, DARK_FOREGROUND].map((fg) => ({
    foreground: fg,
    ratio: contrastRatio(color, parseHexColor(fg) as Rgb),
  }));
  const best = candidates.reduce((a, b) => (b.ratio > a.ratio ? b : a));
  if (best.ratio < MIN_TEXT_CONTRAST) {
    return { ok: false, reason: "insufficient_contrast", suggestion: suggestDarker(color) };
  }
  return { ok: true, primary: toHex(color), foreground: best.foreground, ratio: best.ratio };
}

/** Marca padrão da plataforma, usada quando o tenant não configurou a sua. */
export const DEFAULT_BRAND = { primary: "#1f5b4a", foreground: LIGHT_FOREGROUND } as const;

/** Cores prontas do menu de cores. A primeira é a padrão. */
export const BRAND_PRESETS = [
  { name: "Verde-lousa", color: DEFAULT_BRAND.primary },
  { name: "Petróleo", color: "#0f5e6b" },
  { name: "Azul-caneta", color: "#1b4f9c" },
  { name: "Azul-marinho", color: "#1e3a5f" },
  { name: "Roxo", color: "#5b3a86" },
  { name: "Magenta", color: "#a3265f" },
  { name: "Vinho", color: "#7a2438" },
  { name: "Tijolo", color: "#9c3d1f" },
  { name: "Mostarda", color: "#e0a526" },
  { name: "Grafite", color: "#3a4450" },
] as const;

/**
 * Cor que pode ser usada de fato: se nem o branco nem o quase preto são legíveis sobre ela, vale o
 * tom mais escuro sugerido. `null` quando o texto não é uma cor.
 */
export function usableBrand(value: string): { primary: string; foreground: string } | null {
  let evaluation = evaluateBrandColor(value);
  if (!evaluation.ok && evaluation.reason === "insufficient_contrast") {
    evaluation = evaluateBrandColor(evaluation.suggestion);
  }
  return evaluation.ok ? { primary: evaluation.primary, foreground: evaluation.foreground } : null;
}

/**
 * Tokens de marca e paletas do Material 3 para o `style` do `<html>`; cor ausente ou inválida usa
 * a marca padrão.
 */
export function brandVars(value: string | null | undefined): Record<string, string> {
  const brand = (value ? usableBrand(value) : null) ?? DEFAULT_BRAND;
  return {
    "--brand-primary": brand.primary,
    "--brand-primary-foreground": brand.foreground,
    ...materialVars(brand.primary),
  };
}
