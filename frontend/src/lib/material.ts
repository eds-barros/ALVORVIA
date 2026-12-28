import {
  argbFromHex,
  Hct,
  hexFromArgb,
  SchemeContent,
  type DynamicScheme,
} from "@material/material-color-utilities";

/**
 * Papéis de cor do Material Design 3 usados na interface (ADR-0053). Todos nascem da cor da
 * escola, pela biblioteca oficial do Google, que garante o contraste de cada par texto/fundo.
 */
export const COLOR_ROLES = {
  primary: "primary",
  "on-primary": "onPrimary",
  "primary-container": "primaryContainer",
  "on-primary-container": "onPrimaryContainer",
  "secondary-container": "secondaryContainer",
  "on-secondary-container": "onSecondaryContainer",
  surface: "surface",
  "surface-container-low": "surfaceContainerLow",
  "surface-container": "surfaceContainer",
  "surface-container-high": "surfaceContainerHigh",
  "surface-container-highest": "surfaceContainerHighest",
  "on-surface": "onSurface",
  "on-surface-variant": "onSurfaceVariant",
  outline: "outline",
  "outline-variant": "outlineVariant",
} as const satisfies Record<string, keyof DynamicScheme>;

export type ColorRole = keyof typeof COLOR_ROLES;
export type Palette = Record<ColorRole, string>;

/** Paleta clara ou escura a partir de uma cor `#rrggbb`. `SchemeContent` conserva o tom escolhido. */
export function materialPalette(source: string, dark: boolean): Palette {
  const scheme = new SchemeContent(Hct.fromInt(argbFromHex(source)), dark, 0);
  return Object.fromEntries(
    Object.entries(COLOR_ROLES).map(([role, key]) => [role, hexFromArgb(scheme[key])]),
  ) as Palette;
}

/** Variáveis CSS das duas paletas: `--md-light-*` e `--md-dark-*`; o tema escolhe em globals.css. */
export function materialVars(source: string): Record<string, string> {
  return Object.fromEntries(
    (["light", "dark"] as const).flatMap((theme) =>
      Object.entries(materialPalette(source, theme === "dark")).map(([role, color]) => [
        `--md-${theme}-${role}`,
        color,
      ]),
    ),
  );
}
