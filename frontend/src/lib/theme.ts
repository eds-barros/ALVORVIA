/**
 * Preferência de tema (claro, escuro ou do sistema).
 *
 * Fica no cookie `alv_theme`, sem dado pessoal e legível pelo JavaScript (não é sessão). O
 * servidor lê o cookie e grava `data-theme` no `<html>`, então a página já nasce no tema
 * certo, sem script inline (a CSP exige nonce) e sem piscar.
 */
export const THEME_COOKIE = "alv_theme";
export const THEMES = ["light", "dark", "system"] as const;
export type Theme = (typeof THEMES)[number];

const ONE_YEAR_SECONDS = 365 * 24 * 60 * 60;

export function parseTheme(value: string | null | undefined): Theme {
  return THEMES.includes(value as Theme) ? (value as Theme) : "system";
}

/** Valor do atributo `data-theme`; `undefined` deixa o CSS seguir `prefers-color-scheme`. */
export function themeAttribute(theme: Theme): "light" | "dark" | undefined {
  return theme === "system" ? undefined : theme;
}

export function themeCookie(theme: Theme, secure: boolean): string {
  return [
    `${THEME_COOKIE}=${theme}`,
    "Path=/",
    `Max-Age=${ONE_YEAR_SECONDS}`,
    "SameSite=Lax",
    ...(secure ? ["Secure"] : []),
  ].join("; ");
}

/** Aplica o tema na página atual e grava a preferência. */
export function applyTheme(theme: Theme): void {
  const attribute = themeAttribute(theme);
  if (attribute) document.documentElement.dataset.theme = attribute;
  else delete document.documentElement.dataset.theme;
  // Cookie sem dado pessoal; a API Cookie Store ainda não existe em todos os navegadores.
  document.cookie = themeCookie(theme, window.location.protocol === "https:");
}
