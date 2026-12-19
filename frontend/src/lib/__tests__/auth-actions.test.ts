import { beforeEach, describe, expect, it, vi } from "vitest";

import { handleAuthAction } from "@/lib/auth/actions";
import { resetRefreshCache } from "@/lib/auth/refresh";
import { parseServerConfig } from "@/lib/config";
import { fakeJwt, jsonResponse } from "@/test/jwt";

const config = parseServerConfig({
  API_INTERNAL_URL: "http://api:8000",
  ALVORVIA_BASE_DOMAIN: "alvorvia.com.br",
  ALVORVIA_CONSOLE_HOST: "console.alvorvia.com.br",
  SESSION_COOKIE_SECURE: "true",
  TRUSTED_PROXY_COUNT: "1",
});

const TENANT = "https://alfa123.alvorvia.com.br";
const CONSOLE = "https://console.alvorvia.com.br";

function post(base: string, action: string, body: unknown, headers: Record<string, string> = {}) {
  const url = new URL(`/api/auth/${action}`, base);
  return new Request(url, {
    method: "POST",
    headers: {
      host: url.host,
      origin: url.origin,
      "content-type": "application/json",
      ...headers,
    },
    body: JSON.stringify(body),
  });
}

type FetchMock = ReturnType<typeof vi.fn<(url: URL, init: RequestInit) => Promise<Response>>> &
  typeof fetch;

function api(...responses: Response[]): FetchMock {
  const mock = vi.fn<(url: URL, init: RequestInit) => Promise<Response>>();
  for (const response of responses) mock.mockResolvedValueOnce(response);
  return mock as FetchMock;
}

const SESSION = {
  user: { id: "u1" },
  context: "tenant",
  tenant: { slug: "alfa123" },
  amr: ["pwd"],
};

beforeEach(() => resetRefreshCache());

describe("login", () => {
  it("guarda os tokens em cookies httpOnly e não os devolve ao navegador", async () => {
    const access = fakeJwt(900);
    const fetchMock = api(
      jsonResponse({
        status: "authenticated",
        access,
        refresh: "r1",
        access_expires_in: 900,
        session: SESSION,
      }),
    );
    const response = await handleAuthAction(
      "login",
      post(
        TENANT,
        "login",
        { login: "ana@ex.com", password: "segredo" },
        {
          "x-forwarded-for": "6.6.6.6, 200.1.1.1",
          "user-agent": "Teste/1.0",
        },
      ),
      config,
      fetchMock,
    );
    expect(response.status).toBe(200);
    const body = (await response.json()) as Record<string, unknown>;
    expect(body).toEqual({ status: "authenticated", session: SESSION });
    expect(JSON.stringify(body)).not.toContain("r1");

    const cookies = response.headers.getSetCookie();
    expect(cookies[0]).toMatch(
      /^__Host-alv_at=.+; Path=\/; Max-Age=900; HttpOnly; SameSite=Lax; Secure$/,
    );
    expect(cookies[1]).toMatch(/^__Host-alv_rt=r1; Path=\/; Max-Age=43200; HttpOnly/);
    expect(cookies[2]).toMatch(/^__Host-alv_pa=; Path=\/; Max-Age=0/);

    const [url, init] = fetchMock.mock.calls[0]!;
    expect(String(url)).toBe("http://api:8000/api/v1/auth/login/");
    const headers = new Headers(init.headers);
    expect(headers.get("x-tenant")).toBe("alfa123");
    expect(headers.get("x-forwarded-for")).toBe("200.1.1.1");
    expect(headers.get("user-agent")).toBe("Teste/1.0");
    expect(headers.get("authorization")).toBeNull();
  });

  it("etapa de MFA guarda a pré-autenticação em cookie e devolve só o status", async () => {
    const response = await handleAuthAction(
      "login",
      post(TENANT, "login", { login: "ana@ex.com", password: "x" }),
      config,
      api(jsonResponse({ status: "mfa_required", preauth_token: "pa.1" })),
    );
    expect(await response.json()).toEqual({ status: "mfa_required" });
    expect(response.headers.getSetCookie()).toEqual([
      "__Host-alv_pa=pa.1; Path=/; Max-Age=300; HttpOnly; SameSite=Lax; Secure",
    ]);
  });

  it("repassa o erro padronizado e o Retry-After do bloqueio", async () => {
    const response = await handleAuthAction(
      "login",
      post(TENANT, "login", { login: "ana@ex.com", password: "x" }),
      config,
      api(
        jsonResponse({ code: "login_locked", detail: "Bloqueado.", errors: {} }, 429, {
          "Retry-After": "900",
          "X-Interno": "nao",
        }),
      ),
    );
    expect(response.status).toBe(429);
    expect(response.headers.get("retry-after")).toBe("900");
    expect(response.headers.get("x-interno")).toBeNull();
    expect(((await response.json()) as { code: string }).code).toBe("login_locked");
  });

  it("valida o corpo antes de chamar a API", async () => {
    const fetchMock = api();
    const response = await handleAuthAction(
      "login",
      post(TENANT, "login", { login: "" }),
      config,
      fetchMock,
    );
    expect(response.status).toBe(422);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("API fora do ar vira 502 padronizado", async () => {
    const fetchMock = vi.fn(async () => Promise.reject(new TypeError("offline")));
    const response = await handleAuthAction(
      "login",
      post(TENANT, "login", { login: "a", password: "b" }),
      config,
      fetchMock,
    );
    expect(response.status).toBe(502);
  });
});

describe("Console", () => {
  it("seleção de instituição no Console oferece links para o host de cada tenant", async () => {
    const response = await handleAuthAction(
      "login",
      post(CONSOLE, "login", { login: "ana@ex.com", password: "x" }),
      config,
      api(
        jsonResponse({
          status: "select_tenant",
          preauth_token: "pa.2",
          options: [
            { target: "platform", type: "platform", tenant: null },
            {
              target: "tenant:3f1e0f0e-0000-4000-8000-000000000001",
              type: "tenant",
              tenant: { id: "t1", slug: "alfa123", display_name: "Colégio Alfa" },
            },
            {
              target: "tenant:x",
              type: "tenant",
              tenant: { id: "t2", slug: "../mal", display_name: "X" },
            },
          ],
        }),
      ),
    );
    const body = (await response.json()) as { options: { url: string | null }[] };
    expect(body.options.map((o) => o.url)).toEqual([null, "https://alfa123.alvorvia.com.br/login"]);
  });

  it("links para a instituição incluem a porta pública, quando configurada", async () => {
    const localEnv = {
      API_INTERNAL_URL: "http://localhost:8000",
      ALVORVIA_BASE_DOMAIN: "alvorvia.localhost",
      ALVORVIA_CONSOLE_HOST: "console.alvorvia.localhost",
      SESSION_COOKIE_SECURE: "false",
      ALVORVIA_PUBLIC_SCHEME: "http",
      ALVORVIA_PUBLIC_PORT: "3000",
    };
    const local = parseServerConfig(localEnv);
    const fetchMock = vi.fn(async () =>
      jsonResponse({
        status: "select_tenant",
        preauth_token: "pa.9",
        options: [
          {
            target: "tenant:3f1e0f0e-0000-4000-8000-000000000001",
            type: "tenant",
            tenant: { id: "t1", slug: "alfa123", display_name: "Colégio Alfa" },
          },
        ],
      }),
    );
    const response = await handleAuthAction(
      "login",
      post("http://console.alvorvia.localhost:3000", "login", { login: "a@b.co", password: "x" }),
      local,
      fetchMock as unknown as typeof fetch,
    );
    const body = (await response.json()) as { options: { url: string | null }[] };
    expect(body.options[0]?.url).toBe("http://alfa123.alvorvia.localhost:3000/login");
    expect(() => parseServerConfig({ ...localEnv, ALVORVIA_PUBLIC_PORT: "80a" })).toThrow();
  });

  it("recusa selecionar uma instituição a partir do host do Console", async () => {
    const fetchMock = api();
    const response = await handleAuthAction(
      "select",
      post(
        CONSOLE,
        "select",
        { target: "tenant:3f1e0f0e-0000-4000-8000-000000000001" },
        { cookie: "__Host-alv_pa=pa.2" },
      ),
      config,
      fetchMock,
    );
    expect(response.status).toBe(403);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("sessão de instituição emitida no Console é revogada e não grava cookies", async () => {
    const fetchMock = api(
      jsonResponse({
        status: "authenticated",
        access: fakeJwt(900),
        refresh: "r9",
        access_expires_in: 900,
        session: SESSION,
      }),
      new Response(null, { status: 204 }),
    );
    const response = await handleAuthAction(
      "login",
      post(CONSOLE, "login", { login: "ana@ex.com", password: "x" }),
      config,
      fetchMock,
    );
    expect(response.status).toBe(403);
    expect(((await response.json()) as { code: string }).code).toBe("use_tenant_host");
    expect(response.headers.getSetCookie()).toEqual([]);
    const [url, init] = fetchMock.mock.calls[1]!;
    expect(String(url)).toBe("http://api:8000/api/v1/auth/logout/");
    expect(JSON.parse(String(init.body))).toEqual({ refresh: "r9" });
  });
});

describe("MFA", () => {
  it("verificação usa a pré-autenticação do cookie", async () => {
    const fetchMock = api(
      jsonResponse({
        status: "authenticated",
        access: fakeJwt(900),
        refresh: "r1",
        access_expires_in: 900,
        session: SESSION,
      }),
    );
    const response = await handleAuthAction(
      "mfa-verify",
      post(TENANT, "mfa-verify", { code: "123456" }, { cookie: "__Host-alv_pa=pa.1" }),
      config,
      fetchMock,
    );
    expect(response.status).toBe(200);
    expect(JSON.parse(String(fetchMock.mock.calls[0]![1].body))).toEqual({
      preauth_token: "pa.1",
      code: "123456",
    });
  });

  it("sem pré-autenticação pede para entrar de novo", async () => {
    const response = await handleAuthAction(
      "mfa-verify",
      post(TENANT, "mfa-verify", { code: "123456" }),
      config,
      api(),
    );
    expect(response.status).toBe(401);
    expect(((await response.json()) as { code: string }).code).toBe("preauth_expired");
  });

  it("pré-autenticação expirada na API apaga o cookie", async () => {
    const response = await handleAuthAction(
      "mfa-verify",
      post(TENANT, "mfa-verify", { code: "123456" }, { cookie: "__Host-alv_pa=pa.1" }),
      config,
      api(jsonResponse({ code: "preauth_expired", detail: "Expirou." }, 401)),
    );
    expect(response.headers.getSetCookie()[0]).toMatch(/^__Host-alv_pa=; .*Max-Age=0/);
  });

  it("configuração devolve o QR Code como data URI", async () => {
    const response = await handleAuthAction(
      "mfa-setup",
      post(TENANT, "mfa-setup", {}, { cookie: "__Host-alv_pa=pa.3" }),
      config,
      api(jsonResponse({ secret: "ABC", otpauth_uri: "otpauth://x", qr_svg: "<svg/>" })),
    );
    const body = (await response.json()) as { qr: string; secret: string };
    expect(body.secret).toBe("ABC");
    expect(body.qr).toBe(`data:image/svg+xml;base64,${btoa("<svg/>")}`);
  });

  it("ativação na conta renova o access token antes de chamar a API", async () => {
    const fresh = fakeJwt(900);
    const fetchMock = api(
      jsonResponse({ access: fresh, refresh: "r2", access_expires_in: 900, session: SESSION }),
      jsonResponse({ status: "mfa_enabled", recovery_codes: ["AAAA-1111"] }),
    );
    const response = await handleAuthAction(
      "mfa-confirm",
      post(
        TENANT,
        "mfa-confirm",
        { code: "123456" },
        {
          cookie: `__Host-alv_at=${fakeJwt(1)}; __Host-alv_rt=r1`,
        },
      ),
      config,
      fetchMock,
    );
    expect(await response.json()).toEqual({ status: "mfa_enabled", recovery_codes: ["AAAA-1111"] });
    expect(String(fetchMock.mock.calls[0]![0])).toMatch(/auth\/refresh\/$/);
    expect(new Headers(fetchMock.mock.calls[1]![1].headers).get("authorization")).toBe(
      `Bearer ${fresh}`,
    );
    expect(response.headers.getSetCookie()[0]).toContain(`__Host-alv_at=${fresh}`);
  });
});

describe("senha, convite e logout", () => {
  it("pedido de redefinição é sempre aceito", async () => {
    const response = await handleAuthAction(
      "password-forgot",
      post(TENANT, "password-forgot", { login: "ana@ex.com" }),
      config,
      api(new Response(null, { status: 202 })),
    );
    expect(await response.json()).toEqual({ status: "accepted" });
  });

  it("redefinição concluída apaga os cookies de sessão", async () => {
    const response = await handleAuthAction(
      "password-reset",
      post(TENANT, "password-reset", { uid: "u", token: "t", new_password: "nova-senha-123" }),
      config,
      api(new Response(null, { status: 204 })),
    );
    expect(response.status).toBe(200);
    expect(response.headers.getSetCookie()).toHaveLength(3);
  });

  it("erro de senha fraca chega com os erros por campo", async () => {
    const response = await handleAuthAction(
      "invitation-accept",
      post(TENANT, "invitation-accept", { token: "t", password: "123" }),
      config,
      api(
        jsonResponse(
          { code: "weak_password", detail: "Fraca.", errors: { password: ["Curta."] } },
          422,
        ),
      ),
    );
    expect(response.status).toBe(422);
    expect(((await response.json()) as { errors: unknown }).errors).toEqual({
      password: ["Curta."],
    });
  });

  it("logout revoga o refresh e apaga os cookies mesmo se a API falhar", async () => {
    const fetchMock = vi.fn(async () => Promise.reject(new TypeError("offline")));
    const response = await handleAuthAction(
      "logout",
      post(TENANT, "logout", {}, { cookie: `__Host-alv_at=${fakeJwt(600)}; __Host-alv_rt=r1` }),
      config,
      fetchMock,
    );
    expect(response.status).toBe(204);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(response.headers.getSetCookie().every((c) => c.includes("Max-Age=0"))).toBe(true);
  });

  it("logout global encerra as sessões e apaga os cookies", async () => {
    const fetchMock = api(new Response(null, { status: 204 }));
    const response = await handleAuthAction(
      "logout-all",
      post(TENANT, "logout-all", {}, { cookie: `__Host-alv_at=${fakeJwt(600)}` }),
      config,
      fetchMock,
    );
    expect(response.status).toBe(204);
    expect(String(fetchMock.mock.calls[0]![0])).toMatch(/auth\/logout-all\/$/);
  });
});

describe("proteções", () => {
  it("rejeita ação desconhecida, método, CSRF e corpo inválido", async () => {
    const fetchMock = api();
    expect(
      (await handleAuthAction("refresh", post(TENANT, "refresh", {}), config, fetchMock)).status,
    ).toBe(404);

    const get = new Request(`${TENANT}/api/auth/login`, {
      headers: { host: "alfa123.alvorvia.com.br" },
    });
    expect((await handleAuthAction("login", get, config, fetchMock)).status).toBe(405);

    const csrf = post(
      TENANT,
      "login",
      { login: "a", password: "b" },
      { origin: "https://evil.com" },
    );
    expect((await handleAuthAction("login", csrf, config, fetchMock)).status).toBe(403);

    const broken = new Request(`${TENANT}/api/auth/login`, {
      method: "POST",
      headers: { host: "alfa123.alvorvia.com.br", origin: TENANT },
      body: "{nao-json",
    });
    expect((await handleAuthAction("login", broken, config, fetchMock)).status).toBe(400);

    const huge = post(TENANT, "login", { login: "a", password: "x".repeat(20_000) });
    expect((await handleAuthAction("login", huge, config, fetchMock)).status).toBe(400);
    expect(fetchMock).not.toHaveBeenCalled();
  });
});
