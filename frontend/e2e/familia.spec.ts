import { expect, test } from "@playwright/test";

import { sessionFile } from "./apoio";

test.use({ storageState: sessionFile("resp0"), viewport: { width: 390, height: 844 } });

/** HU-POR-002 e HU-FIN-002: a família vê a parcela e gera o PIX. */
test("Família gera o PIX da parcela em aberto", async ({ page }) => {
  await page.goto("/portal/financeiro");
  const open = page.getByRole("list", { name: "Parcelas em aberto" }).getByRole("link");
  await open.last().click();
  await page.getByRole("button", { name: /^Gerar PIX/ }).click();
  await expect(page.getByAltText("QR Code do PIX desta parcela")).toBeVisible();
  await expect(page.getByRole("button", { name: "Copiar código PIX" })).toBeVisible();
});

test("Família acompanha boletim, provas e avisos", async ({ page }) => {
  await page.goto("/portal/academico");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Acadêmico");
  await expect(page.getByText("Matemática").first()).toBeVisible();
  await page.goto("/portal/avisos");
  await page.getByText("Comunicado 0", { exact: true }).first().click();
  await expect(page.getByText("Texto do comunicado.").first()).toBeVisible();
});

/** RN de vínculo familiar: trocar o identificador no pedido não abre dado de outro aluno. */
test("Família não alcança aluno de outra família", async ({ page, browser }) => {
  const other = await browser.newPage({ storageState: sessionFile("secretary0") });
  await other.goto("/app");
  const strangers = await other.evaluate(async () => {
    const r = await fetch("/api/bff/people/students?page_size=100");
    return ((await r.json()).results as { id: string }[]).map((s) => s.id);
  });
  expect(strangers.length).toBeGreaterThan(20);
  await page.goto("/portal");
  const seen = await page.evaluate(async (ids) => {
    const own = (
      (await (await fetch("/api/bff/portal/context")).json()).students as { id: string }[]
    ).map((s) => s.id);
    const open: string[] = [];
    for (const id of ids.filter((x) => !own.includes(x)).slice(0, 10)) {
      for (const path of ["summary", "exams", "frequency", "report-cards"]) {
        const r = await fetch(`/api/bff/academic/portal/students/${id}/${path}`);
        if (r.status !== 404) open.push(`${path}: ${r.status}`);
      }
    }
    return { own: own.length, open };
  }, strangers);
  expect(seen.own).toBeGreaterThan(0);
  expect(seen.open).toEqual([]);
});
