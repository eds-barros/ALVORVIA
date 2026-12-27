import { createHmac } from "node:crypto";
import { readFileSync } from "node:fs";
import { request, type IncomingHttpHeaders } from "node:http";

import AxeBuilder from "@axe-core/playwright";
import { expect, type Page } from "@playwright/test";

/** Senha única da escola fictícia; só existe no banco descartável. */
export const PASSWORD = readFileSync("../backend/perf/seed.py", "utf8").match(
  /^PASSWORD = "([^"]+)"/m,
)![1]!;

export type Role = "director0" | "secretary0" | "finance0" | "prof0" | "resp0";
/** Perfis que passam pela segunda etapa (RN-IAM-003). */
export const MFA_ROLES: readonly Role[] = ["secretary0", "finance0"];

export const sessionFile = (role: Role) => `e2e/.auth/${role}.json`;

/** Código TOTP (RFC 6238) da chave mostrada na tela, como faria o aplicativo autenticador. */
export function totp(secret: string, now = Date.now()): string {
  const bits = [...secret.replace(/[\s=]/g, "").toUpperCase()]
    .map((c) => "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567".indexOf(c).toString(2).padStart(5, "0"))
    .join("");
  const key = Buffer.from((bits.match(/.{8}/g) ?? []).map((b) => Number.parseInt(b, 2)));
  const counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(Math.floor(now / 30_000)));
  const hash = createHmac("sha1", key).update(counter).digest();
  const offset = hash[hash.length - 1]! & 15;
  return String((hash.readUInt32BE(offset) & 0x7fffffff) % 1_000_000).padStart(6, "0");
}

export async function enterPassword(page: Page, login: string, password = PASSWORD) {
  await page.getByLabel("E-mail ou CPF").fill(login);
  await page.getByLabel("Senha", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Entrar" }).click();
}

/**
 * Pedido direto ao servidor, fora do navegador: antivírus que inspecionam HTTP mudam os cabeçalhos
 * vistos pelo Chrome, e só aqui dá para forjar `Origin`.
 */
export function direct(
  path: string,
  options: { method?: string; headers?: Record<string, string>; body?: string } = {},
): Promise<{ status: number; headers: IncomingHttpHeaders }> {
  return new Promise((resolve, reject) => {
    const headers = { host: "perf.alvorvia.localhost:3020", ...options.headers };
    const call = request(
      { host: "127.0.0.1", port: 3020, path, method: options.method ?? "GET", headers },
      (response) => {
        response.resume();
        response.on("end", () =>
          resolve({ status: response.statusCode!, headers: response.headers }),
        );
      },
    );
    call.on("error", reject);
    call.end(options.body);
  });
}

/** Erros de execução, de carregamento e de CSP da página, menos os do antivírus da máquina. */
export function watchErrors(page: Page): string[] {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    const text = `${message.text()} (${message.location().url})`;
    if (message.type() === "error" && !text.includes("kaspersky-labs.com")) errors.push(text);
  });
  return errors;
}

/** WCAG 2.2 AA em navegador real, inclusive contraste (que o jsdom não calcula). */
export async function expectAccessible(page: Page, name: string) {
  const { violations } = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    .analyze();
  const found = violations.flatMap((v) =>
    v.nodes.map(
      (n) => `${name}: ${v.id} em ${n.target.join(" ")} — ${n.any[0]?.message ?? v.help}`,
    ),
  );
  expect(found).toEqual([]);
}
