import { defineConfig, devices } from "@playwright/test";

/**
 * Testes de ponta a ponta (C9.3, docs/operacao/testes-ponta-a-ponta.md).
 *
 * Sobe a API com uma escola fictícia recriada a cada execução e o servidor de produção do
 * Next.js (`pnpm build` antes). Não usa nem altera o ambiente de desenvolvimento (3010/8010).
 */
const python =
  process.env.E2E_PYTHON ??
  (process.platform === "win32" ? ".venv\\Scripts\\python.exe" : ".venv/bin/python");
const chrome = {
  ...devices["Desktop Chrome"],
  channel: (process.env.E2E_CHANNEL ?? "chrome") || undefined,
};

export default defineConfig({
  testDir: "./e2e",
  outputDir: "./e2e/.output",
  // Os roteiros gravam na mesma escola; cada arquivo usa pessoas próprias e roda em paralelo.
  workers: 3,
  forbidOnly: Boolean(process.env.CI),
  // Sem repetição: um teste que só passa na segunda vez esconde um defeito.
  retries: 0,
  timeout: 60_000,
  expect: { timeout: 10_000 },
  reporter: process.env.CI
    ? [["list"], ["html", { open: "never", outputFolder: "e2e/.report" }]]
    : "list",
  use: {
    baseURL: "http://perf.alvorvia.localhost:3020",
    locale: "pt-BR",
    timezoneId: "America/Sao_Paulo",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    { name: "acesso", testMatch: "acesso.setup.ts", use: chrome },
    { name: "roteiros", testMatch: "*.spec.ts", dependencies: ["acesso"], use: chrome },
  ],
  webServer: [
    {
      command: `${python} -m perf.e2e --port 8020`,
      cwd: "../backend",
      url: "http://127.0.0.1:8020/healthz",
      timeout: 240_000,
      reuseExistingServer: false,
      env: { DJANGO_SETTINGS_MODULE: "config.settings.e2e", PYTHONIOENCODING: "utf-8" },
    },
    {
      command: "node e2e/serve.mjs",
      url: "http://127.0.0.1:3020/api/health",
      timeout: 60_000,
      reuseExistingServer: false,
      env: {
        PORT: "3020",
        HOSTNAME: "127.0.0.1",
        API_INTERNAL_URL: "http://127.0.0.1:8020",
        ALVORVIA_BASE_DOMAIN: "alvorvia.localhost",
        ALVORVIA_CONSOLE_HOST: "console.alvorvia.localhost",
        ALVORVIA_PUBLIC_SCHEME: "http",
        ALVORVIA_PUBLIC_PORT: "3020",
        // Como em produção: o Chrome aceita cookies Secure em *.localhost.
        SESSION_COOKIE_SECURE: "true",
        TRUSTED_PROXY_COUNT: "0",
        API_TIMEOUT_MS: "15000",
      },
    },
  ],
});
