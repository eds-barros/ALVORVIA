import { describe, expect, it } from "vitest";

import { isAccessTokenFresh, jwtExpiry } from "@/lib/auth/jwt";
import { authMessage, restartsLogin } from "@/lib/auth/messages";
import { parseIssuedTokens } from "@/lib/auth/refresh";
import { clientIpFrom } from "@/lib/client-ip";
import { formatDate, formatDateTime, formatMoney, localDateTimeToIso } from "@/lib/format";
import { auditActionLabel, membershipStatus, tenantStatus } from "@/lib/labels";
import {
  clearSessionCookies,
  readCookie,
  serializeCookie,
  sessionCookieOptions,
  sessionSetCookies,
  withCookies,
} from "@/lib/session";
import { fakeJwt } from "@/test/jwt";

describe("jwt", () => {
  it("lê o exp sem verificar a assinatura", () => {
    const token = fakeJwt(120);
    expect(jwtExpiry(token)).toBeGreaterThan(Date.now() / 1000);
    expect(isAccessTokenFresh(token)).toBe(true);
  });

  it("considera vencido o token a menos de 30 s do fim", () => {
    expect(isAccessTokenFresh(fakeJwt(20))).toBe(false);
    expect(isAccessTokenFresh(null)).toBe(false);
  });

  it.each(["", "a.b", "a.%%%.c", `x.${btoa("não-json")}.z`, `x.${btoa('{"exp":"1"}')}.z`])(
    "token malformado %s não tem exp",
    (token) => {
      expect(jwtExpiry(token)).toBeNull();
    },
  );
});

describe("clientIpFrom", () => {
  const headers = (xff: string) => new Headers({ "x-forwarded-for": xff });

  it("usa o endereço acrescentado pelo proxy confiável, não o informado pelo cliente", () => {
    expect(clientIpFrom(headers("6.6.6.6, 200.1.1.1"), 1)).toBe("200.1.1.1");
    expect(clientIpFrom(headers("6.6.6.6, 200.1.1.1, 10.0.0.2"), 2)).toBe("200.1.1.1");
    expect(clientIpFrom(headers("200.1.1.1"), 3)).toBe("200.1.1.1");
  });

  it("sem proxy confiável, sem cabeçalho ou com lixo não informa IP", () => {
    expect(clientIpFrom(headers("200.1.1.1"), 0)).toBeNull();
    expect(clientIpFrom(new Headers(), 1)).toBeNull();
    expect(clientIpFrom(headers(" , "), 1)).toBeNull();
    expect(clientIpFrom(headers("<script>"), 1)).toBeNull();
  });
});

describe("cookies de sessão", () => {
  it("serializa com os atributos de segurança", () => {
    expect(serializeCookie("a", "b", sessionCookieOptions(false, 10))).toBe(
      "a=b; Path=/; Max-Age=10; HttpOnly; SameSite=Lax",
    );
    expect(() => serializeCookie("a", "x;y", sessionCookieOptions(true, 1))).toThrow();
  });

  it("limita a vida do access token a 15 minutos", () => {
    const [access] = sessionSetCookies(
      { access: "a", refresh: "r", accessExpiresIn: 99_999 },
      true,
    );
    expect(access).toContain("Max-Age=900");
    expect(clearSessionCookies(false)).toEqual([
      "alv_at=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax",
      "alv_rt=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax",
      "alv_pa=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax",
    ]);
  });

  it("substitui cookies no cabeçalho Cookie preservando os demais", () => {
    expect(withCookies("a=1; b=2; c", { b: "9", d: "4", c: null })).toBe("a=1; b=9; d=4");
    expect(withCookies(null, { a: "1" })).toBe("a=1");
  });

  it("readCookie ignora valor com codificação inválida", () => {
    expect(readCookie(new Headers({ cookie: "a=%E0%A4%A" }), "a")).toBeNull();
  });

  it("parseIssuedTokens exige access e refresh", () => {
    expect(parseIssuedTokens({ access: "a" })).toBeNull();
    expect(parseIssuedTokens(null)).toBeNull();
    expect(parseIssuedTokens({ access: "a", refresh: "r" })).toEqual({
      access: "a",
      refresh: "r",
      accessExpiresIn: 0,
    });
  });
});

describe("mensagens e rótulos", () => {
  it("mensagens fixas do wireframe e reinício do fluxo", () => {
    expect(authMessage("invalid_credentials", "x")).toBe("E-mail ou senha incorretos.");
    expect(authMessage("outro", "da API")).toBe("da API");
    expect(restartsLogin("preauth_expired")).toBe(true);
    expect(restartsLogin("mfa_invalid_code")).toBe(false);
  });

  it("rótulos com fallback para valores desconhecidos", () => {
    expect(membershipStatus("suspended")).toEqual({ label: "Suspenso", tone: "warning" });
    expect(tenantStatus("novo")).toEqual({ label: "novo", tone: "neutral" });
    expect(auditActionLabel("login_failed")).toBe("Falha de login");
    expect(auditActionLabel("x")).toBe("x");
  });
});

describe("formatação pt-BR", () => {
  it("datas no fuso de Brasília e datas puras sem deslocamento", () => {
    expect(formatDateTime("2026-12-18T15:30:00Z")).toBe("18/12/2026, 12:30");
    expect(formatDate("2026-12-01")).toBe("01/12/2026");
    expect(formatDate(null)).toBe("—");
    expect(formatDateTime("inválida")).toBe("—");
  });

  it("valores em reais e conversão do datetime-local", () => {
    expect(formatMoney("1234.5")).toMatch(/R\$\s1\.234,50/);
    expect(formatMoney(null)).toBe("—");
    expect(localDateTimeToIso("2026-12-20T18:00")).toBe("2026-12-20T18:00:00-03:00");
    expect(localDateTimeToIso("ontem")).toBeNull();
  });
});
