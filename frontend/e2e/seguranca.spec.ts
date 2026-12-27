import { expect, test } from "@playwright/test";

import { direct, enterPassword, sessionFile, watchErrors } from "./apoio";

const OTHER_SCHOOL = "http://outra.alvorvia.localhost:3020";

test.describe("sem sessão", () => {
  test("cabeçalhos de segurança da página de login", async ({ page }) => {
    const errors = watchErrors(page);
    const { headers } = await direct("/login");
    expect(headers["strict-transport-security"]).toContain("max-age=31536000");
    expect(headers["x-content-type-options"]).toBe("nosniff");
    expect(headers["x-frame-options"]).toBe("DENY");
    expect(headers["referrer-policy"]).toBe("strict-origin-when-cross-origin");
    expect(headers["x-powered-by"]).toBeUndefined();
    const csp = String(headers["content-security-policy"]);
    expect(csp).toContain("frame-ancestors 'none'");
    expect(csp).toContain("object-src 'none'");
    const scripts = csp.split("; ").find((d) => d.startsWith("script-src"))!;
    expect(scripts).toMatch(/'nonce-[A-Za-z0-9+/=]{20,}'/);
    expect(scripts).not.toContain("unsafe");
    // Cada resposta tem o seu nonce.
    const again = (await direct("/login")).headers["content-security-policy"];
    expect(again).not.toBe(csp);
    // A página funciona sob a própria política: nada foi bloqueado.
    await page.goto("/login");
    await expect(page.getByRole("button", { name: "Entrar" })).toBeEnabled();
    expect(errors).toEqual([]);
  });

  test("área interna leva ao login e volta só para endereço da própria escola", async ({
    page,
  }) => {
    await page.goto("/app/pessoas");
    await expect(page).toHaveURL(/\/login\?next=%2Fapp%2Fpessoas/);
    await page.goto("/login?next=https%3A%2F%2Fexample.com%2F");
    await enterPassword(page, "prof1@perf.example.com");
    await expect(page).toHaveURL(/^http:\/\/perf\.alvorvia\.localhost:3020\/app/);
  });

  test("senha errada e conta inexistente recebem a mesma resposta", async ({ page }) => {
    const messages = [];
    for (const login of ["prof2@perf.example.com", "ninguem@perf.example.com"]) {
      await page.goto("/login");
      await enterPassword(page, login, "senha-errada-123");
      messages.push(
        await page.getByRole("alert").filter({ hasText: "Não foi possível" }).innerText(),
      );
    }
    expect(messages[0]).toBe(messages[1]);
  });
});

test("cookies da sessão ficam fora do alcance do JavaScript e a saída encerra a sessão", async ({
  page,
  context,
}) => {
  await page.goto("/login");
  await enterPassword(page, "resp1@perf.example.com");
  await expect(page).toHaveURL(/\/portal$/);
  const session = (await context.cookies()).filter((c) => /alv_(at|rt)$/.test(c.name));
  expect(session.map((c) => c.name).sort()).toEqual(["__Host-alv_at", "__Host-alv_rt"]);
  for (const cookie of session) {
    expect(cookie).toMatchObject({
      httpOnly: true,
      secure: true,
      sameSite: "Lax",
      path: "/",
      domain: "perf.alvorvia.localhost",
    });
  }
  expect(await page.evaluate(() => document.cookie)).not.toContain("alv_at");
  expect(
    await page.evaluate(() => Object.keys({ ...window.localStorage, ...window.sessionStorage })),
  ).toEqual([]);

  const status = await page.evaluate(
    async () => (await fetch("/api/auth/logout", { method: "POST" })).status,
  );
  expect(status).toBeLessThan(300);
  // Quem copiou os cookies antes da saída também perde o acesso.
  await context.addCookies(session);
  await page.goto("/portal/dados");
  await expect(page).toHaveURL(/\/login/);
});

test.describe("com sessão da Secretaria", () => {
  test.use({ storageState: sessionFile("secretary0") });

  test("pedido vindo de outro site é recusado", async ({ page, context }) => {
    // Outro subdomínio da plataforma: mesmo "site" para o navegador, outra origem.
    await page.goto(`${OTHER_SCHOOL}/login`);
    const outcome = await page.evaluate(async () => {
      try {
        const r = await fetch("http://perf.alvorvia.localhost:3020/api/bff/people", {
          method: "POST",
          credentials: "include",
          mode: "no-cors",
          body: "{}",
        });
        return r.type;
      } catch {
        return "bloqueado";
      }
    });
    expect(["opaque", "bloqueado"]).toContain(outcome);
    // O mesmo pedido direto ao servidor, com os cookies e a origem trocada.
    const cookie = (await context.cookies("http://perf.alvorvia.localhost:3020"))
      .map((c) => `${c.name}=${c.value}`)
      .join("; ");
    const send = (origin: string) =>
      direct("/api/bff/people", {
        method: "POST",
        headers: { cookie, origin, "content-type": "application/json" },
        body: "{}",
      });
    expect((await send("https://example.com")).status).toBe(403);
    expect((await send(OTHER_SCHOOL)).status).toBe(403);
    // Prova de que a recusa vem da origem: com a certa, o pedido chega à validação dos campos.
    expect((await send("http://perf.alvorvia.localhost:3020")).status).toBe(400);
  });

  test("sessão de uma escola não abre a outra", async ({ page, context }) => {
    const mine = (await context.cookies()).filter((c) => c.name.includes("alv_"));
    expect(mine.length).toBeGreaterThan(0);
    await context.addCookies(mine.map((c) => ({ ...c, domain: "outra.alvorvia.localhost" })));
    await page.goto(`${OTHER_SCHOOL}/app/pessoas`);
    await expect(page).toHaveURL(/outra\.alvorvia\.localhost:3020\/login/);
  });

  test("texto com HTML aparece como texto", async ({ page }) => {
    const errors = watchErrors(page);
    const name = `Teste <img src=x onerror="window.__invadido=1"> ${Date.now()}`;
    await page.goto("/app/pessoas");
    const created = await page.evaluate(async (full_name) => {
      const r = await fetch("/api/bff/people", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify({ full_name, birth_date: "1990-01-01", confirm_duplicate: true }),
      });
      return { status: r.status, body: await r.json() };
    }, name);
    expect(created.status).toBe(201);
    await page.goto(`/app/pessoas/${created.body.id}`);
    await expect(page.getByRole("heading", { level: 1 })).toContainText("<img src=x");
    expect(await page.evaluate(() => "__invadido" in window)).toBe(false);
    expect(errors).toEqual([]);
  });

  test("tela sem permissão não abre pelo endereço", async ({ page }) => {
    for (const path of ["/app/privacidade", "/app/auditoria", "/app/financeiro/gateway"]) {
      await page.goto(path);
      await expect(page, path).toHaveURL(/sem-permissao/);
    }
  });
});
