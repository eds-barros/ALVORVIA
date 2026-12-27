import { expect, test } from "@playwright/test";

import { sessionFile } from "./apoio";

// O professor usa o celular em sala (RNF-USA-01).
test.use({ storageState: sessionFile("prof0"), viewport: { width: 390, height: 844 } });

/** HU-ACA-001: registrar a aula, fazer a chamada e lançar uma nota. */
test("Professor registra a aula, faz a chamada e lança nota", async ({ page }) => {
  await page.goto("/app/professor");
  await page.getByRole("button", { name: "Registrar aula" }).first().click();
  const dialog = page.getByRole("dialog");
  await dialog.getByLabel(/Conteúdo dado/).fill("Revisão para a prova");
  await dialog.getByRole("button", { name: "Salvar" }).click();

  await expect(page).toHaveURL(/\/app\/professor\/aulas\//);
  const roster = page.getByRole("list", { name: "Chamada" });
  const total = await roster.getByRole("listitem").count();
  await roster
    .getByRole("button", { name: /, presente$/i })
    .first()
    .click();
  await page.getByRole("button", { name: "Salvar chamada" }).click();
  await expect(page.getByText("1 falta(s) registrada(s).")).toBeVisible();
  await page.reload();
  await expect(page.getByText(`${total - 1} presentes`)).toBeVisible();

  await page.goto("/app/professor/turmas");
  await page.locator('main a[href*="/app/professor/turmas/"]').first().click();
  await page.getByRole("link", { name: /Notas/ }).first().click();
  const grade = page.locator('main input[id^="grade-"]:visible').first();
  await grade.fill("8,5");
  await page.getByRole("button", { name: "Salvar", exact: true }).click();
  await expect(page.getByRole("button", { name: "Salvar", exact: true })).toBeHidden();
  await page.reload();
  await expect(grade).toHaveValue(/^8,5/);
});

test("diário de outra pessoa não abre", async ({ browser, page }) => {
  await page.goto("/app/professor/turmas");
  const mine = await page
    .locator('main a[href*="/app/professor/turmas/"]')
    .first()
    .getAttribute("href");
  const office = await browser.newPage({ storageState: sessionFile("resp0") });
  await office.goto(mine!);
  await expect(office).toHaveURL(/sem-permissao|nao-encontrado/);
});
