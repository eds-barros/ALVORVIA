import { beforeEach, describe, expect, it, vi } from "vitest";

import { resetRefreshCache } from "@/lib/auth/refresh";

import { handleBffRequest, readCookie } from "@/lib/bff/handler";
import { buildUpstreamUrl, forwardToApi, MAX_BODY_BYTES } from "@/lib/bff/upstream";
import { parseServerConfig } from "@/lib/config";
import { fakeJwt, jsonResponse } from "@/test/jwt";

const config = parseServerConfig({
  API_INTERNAL_URL: "http://api.internal:8000",
  ALVORVIA_BASE_DOMAIN: "alvorvia.com.br",
  ALVORVIA_CONSOLE_HOST: "console.alvorvia.com.br",
  SESSION_COOKIE_SECURE: "true",
});

const TENANT_HOST = "colegioalfa.alvorvia.com.br";

function bffRequest(path: string, init: RequestInit & { headers?: Record<string, string> } = {}) {
  return new Request(`https://${TENANT_HOST}/api/bff/${path}`, {
    ...init,
    headers: { host: TENANT_HOST, ...init.headers },
  });
}

function okFetch(body: unknown = { ok: true }, init: ResponseInit = {}) {
  return vi.fn<typeof fetch>(async () => Response.json(body, init));
}

describe("buildUpstreamUrl", () => {
  it("monta caminho sob /api/v1 com barra final e query", () => {
    expect(buildUpstreamUrl("http://api:8000", ["people", "students"], "?page=2")?.toString()).toBe(
      "http://api:8000/api/v1/people/students/?page=2",
    );
  });

  it.each([
    [[]],
    [[".."]],
    [["."]],
    [["a", "..", "b"]],
    [["a%2F..%2Fb"]],
    [["a/b"]],
    [["a\\b"]],
    [[".hidden"]],
  ])("recusa segmentos inseguros %j", (segments) => {
    expect(buildUpstreamUrl("http://api:8000", segments, "")).toBeNull();
  });
});

describe("handleBffRequest", () => {
  it("encaminha com Bearer do cookie, X-Tenant e X-Request-ID; não repassa Cookie", async () => {
    const fetchImpl = okFetch();
    const response = await handleBffRequest(
      bffRequest("people/students", {
        headers: {
          cookie: "__Host-alv_at=token-123; other=x",
          "x-request-id": "req-1",
          accept: "application/json",
          authorization: "Bearer forjado",
          "x-tenant": "outro",
        },
      }),
      ["people", "students"],
      config,
      fetchImpl,
    );
    expect(response.status).toBe(200);
    const [url, init] = fetchImpl.mock.calls[0]!;
    expect(String(url)).toBe("http://api.internal:8000/api/v1/people/students/");
    const headers = init!.headers as Headers;
    expect(headers.get("authorization")).toBe("Bearer token-123");
    expect(headers.get("x-tenant")).toBe("colegioalfa");
    expect(headers.get("x-request-id")).toBe("req-1");
    expect(headers.get("accept")).toBe("application/json");
    expect(headers.get("cookie")).toBeNull();
    expect(init!.redirect).toBe("manual");
  });

  it("sem cookie não envia Authorization", async () => {
    const fetchImpl = okFetch();
    await handleBffRequest(bffRequest("x"), ["x"], config, fetchImpl);
    expect((fetchImpl.mock.calls[0]![1]!.headers as Headers).has("authorization")).toBe(false);
  });

  it("filtra cabeçalhos da resposta: Set-Cookie nunca chega ao navegador", async () => {
    const fetchImpl = vi.fn<typeof fetch>(
      async () =>
        new Response("{}", {
          status: 201,
          headers: {
            "content-type": "application/json",
            "set-cookie": "sessionid=1",
            server: "gunicorn",
            etag: '"v1"',
          },
        }),
    );
    const response = await handleBffRequest(
      bffRequest("x", {
        method: "POST",
        body: "{}",
        headers: { origin: `https://${TENANT_HOST}` },
      }),
      ["x"],
      config,
      fetchImpl,
    );
    expect(response.status).toBe(201);
    expect(response.headers.get("set-cookie")).toBeNull();
    expect(response.headers.get("server")).toBeNull();
    expect(response.headers.get("etag")).toBe('"v1"');
    expect(response.headers.get("cache-control")).toBe("no-store");
    expect(response.headers.get("x-request-id")).toMatch(/^[a-f0-9]{32}$/);
  });

  it("bloqueia POST de outra origem (CSRF)", async () => {
    const fetchImpl = okFetch();
    const response = await handleBffRequest(
      bffRequest("x", { method: "POST", body: "{}", headers: { origin: "https://evil.com" } }),
      ["x"],
      config,
      fetchImpl,
    );
    expect(response.status).toBe(403);
    expect((await response.json()).code).toBe("csrf_failed");
    expect(fetchImpl).not.toHaveBeenCalled();
  });

  it("bloqueia POST sem Origin e sem Sec-Fetch-Site same-origin", async () => {
    const response = await handleBffRequest(
      bffRequest("x", { method: "DELETE" }),
      ["x"],
      config,
      okFetch(),
    );
    expect(response.status).toBe(403);
  });

  it("aceita POST sem Origin quando Sec-Fetch-Site é same-origin", async () => {
    const response = await handleBffRequest(
      bffRequest("x", {
        method: "PATCH",
        body: "{}",
        headers: { "sec-fetch-site": "same-origin" },
      }),
      ["x"],
      config,
      okFetch(),
    );
    expect(response.status).toBe(200);
  });

  it("origin malformado é recusado", async () => {
    const response = await handleBffRequest(
      bffRequest("x", { method: "POST", body: "{}", headers: { origin: "nao é url" } }),
      ["x"],
      config,
      okFetch(),
    );
    expect(response.status).toBe(403);
  });

  it("host desconhecido responde 404 sem chamar a API", async () => {
    const fetchImpl = okFetch();
    const request = new Request("https://evil.com/api/bff/x", { headers: { host: "evil.com" } });
    const response = await handleBffRequest(request, ["x"], config, fetchImpl);
    expect(response.status).toBe(404);
    expect(fetchImpl).not.toHaveBeenCalled();
  });

  it("console encaminha sem X-Tenant", async () => {
    const fetchImpl = okFetch();
    const request = new Request("https://console.alvorvia.com.br/api/bff/platform/tenants", {
      headers: { host: "console.alvorvia.com.br" },
    });
    await handleBffRequest(request, ["platform", "tenants"], config, fetchImpl);
    expect((fetchImpl.mock.calls[0]![1]!.headers as Headers).has("x-tenant")).toBe(false);
  });
});

describe("forwardToApi: falhas", () => {
  const base = {
    apiBaseUrl: "http://api:8000",
    tenantSlug: "alfa",
    accessToken: null,
    requestId: "r1",
    timeoutMs: 1000,
  };

  it("caminho inválido → 404", async () => {
    const response = await forwardToApi(new Request("https://h/api/bff/.."), [".."], {
      ...base,
      fetchImpl: okFetch(),
    });
    expect(response.status).toBe(404);
  });

  it("corpo acima do limite → 413", async () => {
    const request = new Request("https://h/api/bff/x", {
      method: "POST",
      headers: { "content-length": String(MAX_BODY_BYTES + 1) },
    });
    const response = await forwardToApi(request, ["x"], { ...base, fetchImpl: okFetch() });
    expect(response.status).toBe(413);
  });

  it("erro de rede → 502 sem detalhes internos", async () => {
    const fetchImpl = vi.fn<typeof fetch>(async () => {
      throw new TypeError("connect ECONNREFUSED 10.0.0.5:8000");
    });
    const response = await forwardToApi(new Request("https://h/api/bff/x"), ["x"], {
      ...base,
      fetchImpl,
    });
    expect(response.status).toBe(502);
    const text = await response.text();
    expect(text).not.toContain("10.0.0.5");
    expect(JSON.parse(text)).toMatchObject({ code: "upstream_unavailable", request_id: "r1" });
  });

  it("timeout → 504", async () => {
    const fetchImpl = vi.fn<typeof fetch>(async () => {
      throw new DOMException("timeout", "TimeoutError");
    });
    const response = await forwardToApi(new Request("https://h/api/bff/x"), ["x"], {
      ...base,
      fetchImpl,
    });
    expect(response.status).toBe(504);
  });

  it("redirecionamento da API não é repassado", async () => {
    const fetchImpl = vi.fn<typeof fetch>(
      async () =>
        new Response(null, { status: 302, headers: { location: "http://api.internal/x" } }),
    );
    const response = await forwardToApi(new Request("https://h/api/bff/x"), ["x"], {
      ...base,
      fetchImpl,
    });
    expect(response.status).toBe(502);
    expect(response.headers.get("location")).toBeNull();
  });

  it("erros da API (problem+json) passam inalterados", async () => {
    const fetchImpl = okFetch(
      { code: "module_not_enabled", detail: "Módulo não contratado." },
      {
        status: 403,
        headers: { "content-type": "application/problem+json", "x-request-id": "api-1" },
      },
    );
    const response = await forwardToApi(new Request("https://h/api/bff/x"), ["x"], {
      ...base,
      fetchImpl,
    });
    expect(response.status).toBe(403);
    expect(response.headers.get("x-request-id")).toBe("api-1");
    expect((await response.json()).code).toBe("module_not_enabled");
  });
});

describe("handleBffRequest: sessão", () => {
  beforeEach(() => resetRefreshCache());

  it.each([
    ["POST", "auth/login"],
    ["POST", "auth/refresh"],
    ["POST", "auth/mfa/verify"],
    ["POST", "auth/select-tenant"],
    ["POST", "auth/mfa/confirm"],
    ["GET", "auth/login"],
  ])("bloqueia %s %s, que devolve tokens (use /api/auth)", async (method, path) => {
    const fetchImpl = okFetch();
    const response = await handleBffRequest(
      bffRequest(path, { method, headers: { origin: `https://${TENANT_HOST}` } }),
      path.split("/"),
      config,
      fetchImpl,
    );
    expect(response.status).toBe(404);
    expect(fetchImpl).not.toHaveBeenCalled();
  });

  it("permite GET auth/session e POST auth/password/change", async () => {
    const fetchImpl = okFetch();
    await handleBffRequest(bffRequest("auth/session"), ["auth", "session"], config, fetchImpl);
    await handleBffRequest(
      bffRequest("auth/password/change", {
        method: "POST",
        headers: { origin: `https://${TENANT_HOST}` },
        body: "{}",
      }),
      ["auth", "password", "change"],
      config,
      fetchImpl,
    );
    expect(fetchImpl).toHaveBeenCalledTimes(2);
  });

  it("renova o token antes de encaminhar e grava os cookies novos antes dos da resposta", async () => {
    const fresh = fakeJwt(900);
    const fetchImpl = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(
        jsonResponse({ access: fresh, refresh: "r2", access_expires_in: 900, session: {} }),
      )
      .mockResolvedValueOnce(Response.json({ ok: true }));
    const response = await handleBffRequest(
      bffRequest("access/me", {
        headers: { cookie: `__Host-alv_at=${fakeJwt(10)}; __Host-alv_rt=r1` },
      }),
      ["access", "me"],
      config,
      fetchImpl,
    );
    expect(response.status).toBe(200);
    const forwarded = new Headers(fetchImpl.mock.calls[1]![1]!.headers);
    expect(forwarded.get("authorization")).toBe(`Bearer ${fresh}`);
    const cookies = response.headers.getSetCookie();
    expect(cookies[0]).toContain(`__Host-alv_at=${fresh}`);
    expect(cookies[1]).toContain("__Host-alv_rt=r2");
  });

  it("refresh recusado: segue sem token e não apaga os cookies", async () => {
    const fetchImpl = vi
      .fn<typeof fetch>()
      .mockResolvedValueOnce(jsonResponse({ code: "token_invalid", detail: "x" }, 401))
      .mockResolvedValueOnce(jsonResponse({ code: "not_authenticated", detail: "x" }, 401));
    const response = await handleBffRequest(
      bffRequest("access/me", { headers: { cookie: "__Host-alv_rt=velho" } }),
      ["access", "me"],
      config,
      fetchImpl,
    );
    expect(response.status).toBe(401);
    expect(new Headers(fetchImpl.mock.calls[1]![1]!.headers).get("authorization")).toBeNull();
    expect(response.headers.getSetCookie()).toEqual([]);
  });

  it("renovações simultâneas do mesmo refresh viram uma só chamada", async () => {
    const fresh = fakeJwt(900);
    const fetchImpl = vi.fn<typeof fetch>(async (url) =>
      String(url).endsWith("/auth/refresh/")
        ? jsonResponse({ access: fresh, refresh: "r2", access_expires_in: 900, session: {} })
        : Response.json({ ok: true }),
    );
    const call = () =>
      handleBffRequest(
        bffRequest("access/me", { headers: { cookie: "__Host-alv_rt=r1" } }),
        ["access", "me"],
        config,
        fetchImpl,
      );
    await Promise.all([call(), call(), call()]);
    const refreshes = fetchImpl.mock.calls.filter(([url]) =>
      String(url).endsWith("/auth/refresh/"),
    );
    expect(refreshes).toHaveLength(1);
  });
});

describe("readCookie", () => {
  it("lê e decodifica o cookie pedido", () => {
    const headers = new Headers({ cookie: "a=1; alv_at=x%20y; broken; b=2" });
    expect(readCookie(headers, "alv_at")).toBe("x y");
    expect(readCookie(headers, "zzz")).toBeNull();
    expect(readCookie(new Headers(), "a")).toBeNull();
  });
});
