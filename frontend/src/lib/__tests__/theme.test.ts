import { afterEach, describe, expect, it } from "vitest";

import { applyTheme, parseTheme, themeAttribute, themeCookie } from "@/lib/theme";

describe("tema", () => {
  afterEach(() => {
    delete document.documentElement.dataset.theme;
    document.cookie = "alv_theme=; Max-Age=0; Path=/";
  });

  it("valor desconhecido ou ausente vira o tema do sistema", () => {
    expect(parseTheme("dark")).toBe("dark");
    expect(parseTheme("light")).toBe("light");
    expect(parseTheme(undefined)).toBe("system");
    expect(parseTheme("<script>")).toBe("system");
  });

  it("tema do sistema não grava data-theme (o CSS segue prefers-color-scheme)", () => {
    expect(themeAttribute("system")).toBeUndefined();
    expect(themeAttribute("dark")).toBe("dark");
  });

  it("cookie de preferência sem dado pessoal, com Secure em HTTPS", () => {
    expect(themeCookie("dark", true)).toBe(
      "alv_theme=dark; Path=/; Max-Age=31536000; SameSite=Lax; Secure",
    );
    expect(themeCookie("light", false)).not.toContain("Secure");
  });

  it("aplica e remove o tema no documento", () => {
    applyTheme("dark");
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(document.cookie).toContain("alv_theme=dark");
    applyTheme("system");
    expect(document.documentElement.dataset.theme).toBeUndefined();
  });
});
