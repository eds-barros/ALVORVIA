import { expect, test } from "@playwright/test";

import { expectAccessible, sessionFile, watchErrors, type Role } from "./apoio";

const PAGES: [Role | null, string[]][] = [
  [null, ["/login", "/esqueci-senha", "/pre-matricula"]],
  [
    "director0",
    [
      "/app",
      "/app/relatorios",
      "/app/academico",
      "/app/financeiro/inadimplencia",
      "/app/financeiro/fluxo-de-caixa",
      "/app/calendario",
      "/app/ocorrencias",
      "/app/ocorrencias/tipos",
    ],
  ],
  [
    "secretary0",
    [
      "/app/pessoas",
      "/app/matriculas",
      "/app/matriculas/nova",
      "/app/matriculas/documentos",
      "/app/academico/horarios",
      "/app/academico/horarios/configuracao",
      "/app/almoxarifado",
      "/app/almoxarifado/movimentos",
      "/app/almoxarifado/requisicoes",
      "/app/almoxarifado/itens",
      "/app/turmas",
      "/app/comunicacao",
    ],
  ],
  [
    "finance0",
    [
      "/app/financeiro",
      "/app/financeiro/planos",
      "/app/financeiro/regua",
      "/app/financeiro/contas-a-pagar",
      "/app/financeiro/contas-a-pagar/fornecedores",
    ],
  ],
  [
    "prof0",
    [
      "/app/professor",
      "/app/professor/material",
      "/app/professor/turmas",
      "/app/professor/ocorrencias",
    ],
  ],
  [
    "resp0",
    [
      "/portal",
      "/portal/academico",
      "/portal/financeiro",
      "/portal/avisos",
      "/portal/privacidade",
      "/portal/dados",
      "/portal/ocorrencias",
    ],
  ],
];
const SIZES = { computador: { width: 1280, height: 900 }, celular: { width: 390, height: 844 } };

/** Contraste, rótulos e largura nas telas principais, nos dois temas (RNF-ACE-01, DT-15). */
for (const [role, paths] of PAGES) {
  for (const theme of ["light", "dark"] as const) {
    test(`${role ?? "sem sessão"}, tema ${theme === "light" ? "claro" : "escuro"}`, async ({
      browser,
    }) => {
      test.setTimeout(120_000);
      const context = await browser.newContext({
        baseURL: "http://perf.alvorvia.localhost:3020",
        reducedMotion: "reduce",
        ...(role ? { storageState: sessionFile(role) } : {}),
      });
      await context.addCookies([
        { name: "alv_theme", value: theme, domain: "perf.alvorvia.localhost", path: "/" },
      ]);
      const page = await context.newPage();
      const errors = watchErrors(page);
      for (const path of paths) {
        for (const [size, viewport] of Object.entries(SIZES)) {
          await page.setViewportSize(viewport);
          await page.goto(path);
          await expect(page.getByRole("heading", { level: 1 }).first()).toBeVisible();
          await expect(page.locator("html")).toHaveAttribute("data-theme", theme);
          expect(new URL(page.url()).pathname, "a tela abriu para o perfil").toBe(path);
          const name = `${path} (${theme}, ${size})`;
          await expectAccessible(page, name);
          const excess = await page.evaluate(
            () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
          );
          expect(excess, `${name} rola para o lado`).toBeLessThanOrEqual(0);
        }
      }
      expect(errors).toEqual([]);
      await context.close();
    });
  }
}
