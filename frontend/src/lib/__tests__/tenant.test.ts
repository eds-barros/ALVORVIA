import { describe, expect, it } from "vitest";

import { isValidSlug, normalizeHost, resolveHost } from "@/lib/tenant";

const settings = { baseDomain: "alvorvia.com.br", consoleHost: "console.alvorvia.com.br" };

describe("normalizeHost", () => {
  it.each([
    ["Alfa.Alvorvia.com.br:443", "alfa.alvorvia.com.br"],
    ["alfa.alvorvia.com.br.", "alfa.alvorvia.com.br"],
    ["[::1]:3000", ""],
    [null, ""],
    ["", ""],
  ])("%s → %s", (raw, expected) => {
    expect(normalizeHost(raw)).toBe(expected);
  });
});

describe("resolveHost", () => {
  it("resolve o subdomínio do tenant", () => {
    expect(resolveHost("colegioalfa.alvorvia.com.br", settings)).toEqual({
      kind: "tenant",
      host: "colegioalfa.alvorvia.com.br",
      slug: "colegioalfa",
    });
  });

  it("resolve o console", () => {
    expect(resolveHost("console.alvorvia.com.br:443", settings).kind).toBe("console");
  });

  it.each([
    "alvorvia.com.br",
    "www.alvorvia.com.br",
    "api.alvorvia.com.br",
    "a.b.alvorvia.com.br",
    "colegio-alfa.alvorvia.com.br",
    "1alfa.alvorvia.com.br",
    "alfa.alvorvia.com.br.evil.com",
    "evilalvorvia.com.br",
    "colegioalfa.example.com",
  ])("rejeita %s", (host) => {
    expect(resolveHost(host, settings).kind).toBe("unknown");
  });
});

describe("isValidSlug", () => {
  it("segue a regra do backend", () => {
    expect(isValidSlug("abc")).toBe(true);
    expect(isValidSlug("ab")).toBe(false);
    expect(isValidSlug("a".repeat(41))).toBe(false);
    expect(isValidSlug("console")).toBe(false);
  });
});
