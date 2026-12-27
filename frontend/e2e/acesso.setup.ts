import { expect, test } from "@playwright/test";

import { enterPassword, MFA_ROLES, sessionFile, totp, type Role } from "./apoio";

const HOME: Record<Role, RegExp> = {
  director0: /\/app$/,
  secretary0: /\/app$/,
  finance0: /\/app$/,
  prof0: /\/app(\/professor)?$/,
  resp0: /\/portal$/,
};

for (const role of Object.keys(HOME) as Role[]) {
  test(`entrar como ${role}`, async ({ page }) => {
    await page.goto("/login");
    await enterPassword(page, `${role}@perf.example.com`);
    if (MFA_ROLES.includes(role)) {
      await expect(page.getByRole("heading", { name: "Proteja sua conta" })).toBeVisible();
      await page.getByRole("button", { name: /Mostrar chave/ }).click();
      const secret = await page.locator("p.font-mono").innerText();
      await page.getByLabel("Código de 6 dígitos").fill(totp(secret));
      await page.getByRole("button", { name: "Continuar" }).click();
      await expect(page.getByRole("heading", { name: "Códigos de recuperação" })).toBeVisible();
      await page.getByRole("checkbox").check();
      await page.getByRole("button", { name: /Continuar|Concluir|Entrar|Ir/ }).click();
    }
    await expect(page).toHaveURL(HOME[role]);
    await page.context().storageState({ path: sessionFile(role) });
  });
}
