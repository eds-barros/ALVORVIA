import { describe, expect, it } from "vitest";

import { isProblem, problemBody, problemResponse } from "@/lib/api/problem";
import { ConfigurationError, parseServerConfig } from "@/lib/config";
import { buildCsp, generateNonce } from "@/lib/csp";
import { ensureRequestId, isSafeRequestId } from "@/lib/request-id";
import { expiredCookieOptions, sessionCookieNames, sessionCookieOptions } from "@/lib/session";

describe("cookies de sessão", () => {
  it("usa prefixo __Host- quando Secure", () => {
    expect(sessionCookieNames(true)).toEqual({
      access: "__Host-alv_at",
      refresh: "__Host-alv_rt",
      preauth: "__Host-alv_pa",
    });
    expect(sessionCookieNames(false)).toEqual({
      access: "alv_at",
      refresh: "alv_rt",
      preauth: "alv_pa",
    });
  });

  it("sempre httpOnly, SameSite=Lax e Path=/", () => {
    expect(sessionCookieOptions(true, 60)).toEqual({
      httpOnly: true,
      secure: true,
      sameSite: "lax",
      path: "/",
      maxAge: 60,
    });
    expect(expiredCookieOptions(true).maxAge).toBe(0);
  });
});

describe("CSP", () => {
  it("scripts só com nonce, sem unsafe-inline nem unsafe-eval em produção", () => {
    const csp = buildCsp("abc", { dev: false });
    const scriptSrc = csp.split("; ").find((d) => d.startsWith("script-src"));
    expect(scriptSrc).toBe("script-src 'self' 'nonce-abc' 'strict-dynamic'");
    expect(csp).toContain("frame-ancestors 'none'");
    expect(csp).toContain("object-src 'none'");
    expect(csp).toContain("connect-src 'self'");
    expect(csp).toContain("upgrade-insecure-requests");
  });

  it("desenvolvimento permite eval e websocket do HMR", () => {
    const csp = buildCsp("abc", { dev: true });
    expect(csp).toContain("'unsafe-eval'");
    expect(csp).toContain("ws:");
    expect(csp).not.toContain("upgrade-insecure-requests");
  });

  it("nonce é aleatório e em base64", () => {
    const a = generateNonce();
    expect(a).toMatch(/^[A-Za-z0-9+/]+=*$/);
    expect(a).not.toBe(generateNonce());
  });
});

describe("request id", () => {
  it("reaproveita valor seguro e substitui inseguro", () => {
    expect(ensureRequestId("abc-123")).toBe("abc-123");
    expect(ensureRequestId("<script>")).toMatch(/^[a-f0-9]{32}$/);
    expect(ensureRequestId(null)).toMatch(/^[a-f0-9]{32}$/);
    expect(isSafeRequestId("a".repeat(65))).toBe(false);
  });
});

describe("problem", () => {
  it("segue o formato do backend", async () => {
    expect(problemBody("x", "y", "r")).toEqual({
      type: "https://docs.alvorvia.com.br/erros/x",
      code: "x",
      detail: "y",
      errors: {},
      request_id: "r",
    });
    const response = problemResponse(502, "upstream_unavailable", "d", "r1");
    expect(response.status).toBe(502);
    expect(response.headers.get("content-type")).toBe("application/problem+json");
    expect(response.headers.get("x-request-id")).toBe("r1");
    expect(isProblem(await response.json())).toBe(true);
    expect(isProblem(null)).toBe(false);
    expect(isProblem({ code: 1 })).toBe(false);
  });
});

describe("configuração", () => {
  const valid = {
    API_INTERNAL_URL: "http://api:8000",
    ALVORVIA_BASE_DOMAIN: "alvorvia.com.br",
    ALVORVIA_CONSOLE_HOST: "console.alvorvia.com.br",
  };

  it("aplica padrões seguros", () => {
    const config = parseServerConfig(valid);
    expect(config.SESSION_COOKIE_SECURE).toBe(true);
    expect(config.API_TIMEOUT_MS).toBe(15000);
  });

  it("interpreta booleanos", () => {
    expect(
      parseServerConfig({ ...valid, SESSION_COOKIE_SECURE: "false" }).SESSION_COOKIE_SECURE,
    ).toBe(false);
  });

  it("falha listando apenas os nomes dos campos", () => {
    expect(() => parseServerConfig({ ...valid, API_INTERNAL_URL: "ftp://segredo" })).toThrow(
      ConfigurationError,
    );
    expect(() => parseServerConfig({ ...valid, API_INTERNAL_URL: "ftp://segredo" })).toThrow(
      /API_INTERNAL_URL/,
    );
    expect(() => parseServerConfig({ ...valid, API_INTERNAL_URL: "ftp://segredo" })).not.toThrow(
      /segredo/,
    );
  });
});
