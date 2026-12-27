import { expect, test } from "@playwright/test";

import { sessionFile } from "./apoio";

const STUDENT = "Aurora Teste da Matrícula";

/** HU-MAT-002, HU-MAT-003 e HU-FIN-004: da matrícula na Secretaria ao recebimento no Financeiro. */
test("Secretaria matricula com contrato, parcelas nascem do plano e o Financeiro dá baixa", async ({
  browser,
}) => {
  const office = await browser.newPage({ storageState: sessionFile("secretary0") });
  await office.goto("/app/matriculas/nova");
  await office.getByLabel("Buscar aluno").fill("Aurora Teste");
  await office.getByRole("button", { name: "Buscar", exact: true }).last().click();
  await office.getByRole("radio", { name: new RegExp(STUDENT) }).check();
  await office.getByRole("radio", { name: /^2º A/ }).first().check();
  await expect(office.getByLabel("Responsável financeiro").last()).toContainText("Marta Teste");
  await office.getByRole("button", { name: "Registrar matrícula" }).click();

  await expect(office.getByRole("heading", { level: 1 })).toHaveText(STUDENT);
  // RN-MAT-006: sem o contrato assinado, a matrícula não pode ser efetivada.
  await expect(office.getByRole("button", { name: "Efetivar matrícula" })).toBeDisabled();
  await office.getByRole("button", { name: "Enviar para assinatura eletrônica" }).click();
  await office.getByRole("button", { name: "Simular assinatura" }).click();
  await expect(office.getByText("Pronta para efetivar")).toBeVisible();
  await office.getByRole("button", { name: "Efetivar matrícula" }).click();
  await office
    .getByRole("dialog")
    .or(office.getByRole("alertdialog"))
    .getByRole("button", { name: "Efetivar" })
    .click();
  await expect(office.getByText("Pronta para efetivar")).toBeHidden();
  await expect(office.getByText("Ativa", { exact: true }).first()).toBeVisible();

  const cashier = await browser.newPage({ storageState: sessionFile("finance0") });
  await cashier.goto("/app/financeiro");
  await cashier.getByLabel("Aluno, RA ou responsável").fill("Aurora Teste");
  await cashier.getByRole("button", { name: "Filtrar" }).click();
  await expect(cashier).toHaveURL(/q=Aurora/);
  const pay = cashier.getByRole("button", { name: /^Registrar pagamento da/ });
  await expect(pay.first()).toBeVisible();
  const before = await pay.count();
  await pay.first().click();
  const dialog = cashier.getByRole("dialog").or(cashier.getByRole("alertdialog"));
  await dialog.getByLabel("Forma").selectOption({ index: 1 });
  await expect(dialog.getByText("R$").last()).toBeVisible();
  await dialog.getByRole("button", { name: "Registrar", exact: true }).click();
  await expect(dialog).toBeHidden();
  await expect(pay).toHaveCount(before - 1);
  await expect(cashier.getByRole("button", { name: /^Estornar o pagamento/ })).toHaveCount(1);
});
