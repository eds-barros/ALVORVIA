import { NextRequest } from "next/server";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { resetRefreshCache } from "@/lib/auth/refresh";
import { resetServerConfigCache } from "@/lib/config";
import { proxy } from "@/proxy";
import { fakeJwt, jsonResponse } from "@/test/jwt";

const ENV = {
  API_INTERNAL_URL: "http://api:8000",
  ALVORVIA_BASE_DOMAIN: "alvorvia.com.br",
  ALVORVIA_CONSOLE_HOST: "console.alvorvia.com.br",
  SESSION_COOKIE_SECURE: "true",
  TRUSTED_PROXY_COUNT: "1",
};

function request(url: string, headers: Record<string, string> = {}) {
  const host = new URL(url).host;
  return new NextRequest(url, { headers: { host, ...headers } });
}

describe("proxy", () => {
  const saved: Record<string, string | undefined> = {};

  beforeEach(() => {
    for (const [key, value] of Object.entries(ENV)) {
      saved[key] = process.env[key];
      process.env[key] = value;
    }
    resetServerConfigCache();
    resetRefreshCache();
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    for (const [key, value] of Object.entries(saved)) {
      if (value === undefined) delete process.env[key];
      else process.env[key] = value;
    }
    resetServerConfigCache();
  });

  it("aplica CSP com nonce e X-Request-ID em toda resposta", async () => {
    const response = await proxy(request("https://alfa123.alvorvia.com.br/login"));
    const csp = response.headers.get("content-security-policy") ?? "";
    expect(csp).toMatch(/script-src 'self' 'nonce-[A-Za-z0-9+/=]+' 'strict-dynamic'/);
    expect(response.headers.get("x-request-id")).toMatch(/^[a-f0-9]{32}$/);
  });

  it("redireciona área protegida sem sessão para o login com next", async () => {
    const response = await proxy(request("https://alfa123.alvorvia.com.br/app/pessoas?unidade=2"));
    expect(response.status).toBe(307);
    const location = new URL(response.headers.get("location") ?? "");
    expect(location.pathname).toBe("/login");
    expect(location.searchParams.get("next")).toBe("/app/pessoas?unidade=2");
  });

  it("deixa passar área protegida com access token válido, sem chamar a API", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);
    const response = await proxy(
      request("https://alfa123.alvorvia.com.br/app", {
        cookie: `__Host-alv_at=${fakeJwt(600)}; __Host-alv_rt=r1`,
      }),
    );
    expect(response.status).toBe(200);
    expect(response.headers.get("x-middleware-request-x-alvorvia-tenant")).toBe("alfa123");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("renova o access token expirado e repassa os cookies novos à página", async () => {
    const access = fakeJwt(900);
    const fetchMock = vi.fn(async (_url: URL, _init: RequestInit) =>
      jsonResponse({ access, refresh: "r2", access_expires_in: 900, session: {} }),
    );
    vi.stubGlobal("fetch", fetchMock);
    const response = await proxy(
      request("https://alfa123.alvorvia.com.br/app", {
        cookie: `__Host-alv_at=${fakeJwt(5)}; __Host-alv_rt=r1; outro=1`,
        "x-forwarded-for": "6.6.6.6, 200.1.1.1",
      }),
    );
    expect(response.status).toBe(200);
    const [url, init] = fetchMock.mock.calls[0]!;
    expect(String(url)).toBe("http://api:8000/api/v1/auth/refresh/");
    const sent = new Headers(init.headers);
    expect(sent.get("x-tenant")).toBe("alfa123");
    expect(sent.get("x-forwarded-for")).toBe("200.1.1.1");
    expect(JSON.parse(String(init.body))).toEqual({ refresh: "r1" });
    const cookies = response.headers.getSetCookie();
    expect(cookies.some((c) => c.startsWith(`__Host-alv_at=${access};`))).toBe(true);
    expect(cookies.some((c) => c.startsWith("__Host-alv_rt=r2;"))).toBe(true);
    const forwarded = response.headers.get("x-middleware-request-cookie") ?? "";
    expect(forwarded).toContain(`__Host-alv_at=${access}`);
    expect(forwarded).toContain("__Host-alv_rt=r2");
    expect(forwarded).toContain("outro=1");
  });

  it("refresh recusado apaga os cookies e leva ao login", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => jsonResponse({ code: "token_invalid", detail: "x" }, 401)),
    );
    const response = await proxy(
      request("https://alfa123.alvorvia.com.br/app/usuarios", { cookie: "__Host-alv_rt=velho" }),
    );
    expect(response.status).toBe(307);
    expect(new URL(response.headers.get("location") ?? "").searchParams.get("next")).toBe(
      "/app/usuarios",
    );
    expect(response.headers.getSetCookie().every((c) => c.includes("Max-Age=0"))).toBe(true);
  });

  it("API indisponível no refresh não derruba a sessão", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => Promise.reject(new TypeError("offline"))),
    );
    const response = await proxy(
      request("https://console.alvorvia.com.br/console", { cookie: "__Host-alv_rt=r1" }),
    );
    expect(response.status).toBe(200);
    expect(response.headers.getSetCookie()).toEqual([]);
  });

  it("descarta cabeçalhos internos forjados pelo cliente", async () => {
    const response = await proxy(
      request("https://console.alvorvia.com.br/login", { "x-alvorvia-tenant": "forjado" }),
    );
    expect(response.headers.get("x-middleware-request-x-alvorvia-tenant")).toBeNull();
    expect(response.headers.get("x-middleware-request-x-alvorvia-host-kind")).toBe("console");
  });

  it("raiz redireciona para a área do host", async () => {
    expect(
      (await proxy(request("https://console.alvorvia.com.br/"))).headers.get("location"),
    ).toMatch(/\/console$/);
    expect(
      (await proxy(request("https://alfa123.alvorvia.com.br/"))).headers.get("location"),
    ).toMatch(/\/app$/);
  });

  it("host desconhecido e área de outro host respondem 404", async () => {
    expect((await proxy(request("https://evil.com/app"))).status).toBe(404);
    expect((await proxy(request("https://console.alvorvia.com.br/app"))).status).toBe(404);
    expect((await proxy(request("https://alfa123.alvorvia.com.br/console"))).status).toBe(404);
  });
});
