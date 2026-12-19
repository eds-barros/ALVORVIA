import { beforeEach, describe, expect, it, vi } from "vitest";

import { resetServerConfigCache } from "@/lib/config";
import { fakeJwt, jsonResponse } from "@/test/jwt";

const state = vi.hoisted(() => ({
  cookies: new Map<string, string>(),
  headers: new Headers(),
}));

vi.mock("next/headers", () => ({
  cookies: async () => ({
    get: (name: string) =>
      state.cookies.has(name) ? { name, value: state.cookies.get(name) } : undefined,
  }),
  headers: async () => state.headers,
}));

const { serverApiGet } = await import("@/lib/server/api");
const { getTenantAccess, loadOrRedirect, requirePermission } = await import("@/lib/server/session");
const { loadAudit, readAuditFilters } = await import("@/lib/server/audit");
const { isUuid, param, queryString } = await import("@/lib/server/params");

beforeEach(() => {
  process.env.API_INTERNAL_URL = "http://api:8000";
  process.env.ALVORVIA_BASE_DOMAIN = "alvorvia.com.br";
  process.env.ALVORVIA_CONSOLE_HOST = "console.alvorvia.com.br";
  process.env.SESSION_COOKIE_SECURE = "true";
  process.env.TRUSTED_PROXY_COUNT = "1";
  resetServerConfigCache();
  state.cookies.clear();
  state.headers = new Headers({
    "x-alvorvia-tenant": "alfa123",
    "x-alvorvia-host-kind": "tenant",
    "x-request-id": "req-1",
    "x-forwarded-for": "6.6.6.6, 200.1.1.1",
  });
  vi.unstubAllGlobals();
});

describe("serverApiGet", () => {
  it("chama a API com o token do cookie, o tenant do host e o IP do cliente", async () => {
    const token = fakeJwt(600);
    state.cookies.set("__Host-alv_at", token);
    const fetchMock = vi.fn(async (_url: URL, _init: RequestInit) => jsonResponse({ ok: 1 }));
    vi.stubGlobal("fetch", fetchMock);
    const result = await serverApiGet<{ ok: number }>("access/me/");
    expect(result).toEqual({ ok: true, status: 200, data: { ok: 1 } });
    const [url, init] = fetchMock.mock.calls[0]!;
    expect(String(url)).toBe("http://api:8000/api/v1/access/me/");
    const headers = new Headers(init.headers);
    expect(headers.get("authorization")).toBe(`Bearer ${token}`);
    expect(headers.get("x-tenant")).toBe("alfa123");
    expect(headers.get("x-forwarded-for")).toBe("200.1.1.1");
    expect(headers.get("x-request-id")).toBe("req-1");
  });

  it("devolve o código do erro ou indisponibilidade", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => jsonResponse({ code: "permission_denied", detail: "x" }, 403)),
    );
    expect(await serverApiGet("x/")).toEqual({ ok: false, status: 403, code: "permission_denied" });
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => Promise.reject(new TypeError("offline"))),
    );
    expect(await serverApiGet("x/")).toEqual({
      ok: false,
      status: 503,
      code: "upstream_unavailable",
    });
  });
});

describe("sessão nas páginas", () => {
  it("401 leva ao login, 403 à página sem permissão e 404 à não encontrada", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => jsonResponse({ code: "session_revoked" }, 401)),
    );
    await expect(getTenantAccess()).rejects.toThrow("NEXT_REDIRECT:/login");
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => jsonResponse({ code: "no_active_role" }, 403)),
    );
    await expect(loadOrRedirect("a/")).rejects.toThrow("NEXT_REDIRECT:/sem-permissao");
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => jsonResponse({ code: "not_found" }, 404)),
    );
    await expect(loadOrRedirect("a/")).rejects.toThrow("NEXT_REDIRECT:/nao-encontrado");
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => jsonResponse({}, 500)),
    );
    await expect(loadOrRedirect("a/")).rejects.toThrow("Serviço indisponível");
  });

  it("requirePermission só passa com a permissão", () => {
    expect(() => requirePermission({ permissions: ["a.b.c"] }, "a.b.c")).not.toThrow();
    expect(() => requirePermission({ permissions: [] }, "a.b.c")).toThrow(
      "NEXT_REDIRECT:/sem-permissao",
    );
  });
});

describe("auditoria e parâmetros", () => {
  it("filtros inválidos são descartados e o cursor vai para a API", async () => {
    expect(
      readAuditFilters({ actor_id: "nao-uuid", action: "login", outcome: ["a", "b"] }),
    ).toEqual({
      from: "",
      to: "",
      action: "login",
      outcome: "",
      entity_type: "",
      actor_id: "",
    });
    const fetchMock = vi.fn(async (_url: URL) =>
      jsonResponse({ next: null, previous: null, results: [] }),
    );
    vi.stubGlobal("fetch", fetchMock);
    const result = await loadAudit("audit/entries/", { action: "login", cursor: "abc" });
    expect(result.ok && result.query).toBe("?action=login");
    expect(String(fetchMock.mock.calls[0]![0])).toBe(
      "http://api:8000/api/v1/audit/entries/?action=login&cursor=abc",
    );
  });

  it("período inválido vira mensagem na tela", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => jsonResponse({ code: "invalid_period", detail: "x" }, 422)),
    );
    const result = await loadAudit("audit/entries/", { from: "2026-12-01", to: "2025-01-01" });
    expect(result.ok).toBe(false);
    expect(!result.ok && result.message).toMatch(/Período inválido/);
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => jsonResponse({ code: "validation_error" }, 422)),
    );
    const other = await loadAudit("audit/entries/", {});
    expect(!other.ok && other.message).toBe("Verifique os filtros informados.");
  });

  it("params e queryString", () => {
    expect(param({ a: "  x  ", b: ["1"] }, "a")).toBe("x");
    expect(param({ b: ["1"] }, "b")).toBe("");
    expect(param({ a: "abcdef" }, "a", 3)).toBe("abc");
    expect(queryString({ a: "1", b: "", c: "x y" })).toBe("?a=1&c=x+y");
    expect(queryString({})).toBe("");
    expect(isUuid("0b9a2f00-0000-4000-8000-000000000001")).toBe(true);
    expect(isUuid("../x")).toBe(false);
  });
});
