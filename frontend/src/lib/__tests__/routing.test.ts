import { describe, expect, it } from "vitest";

import {
  homePathFor,
  isAreaAllowed,
  isProtectedPath,
  isPublicPath,
  safeNextPath,
} from "@/lib/routing";
import type { HostContext } from "@/lib/tenant";

const tenant: HostContext = { kind: "tenant", host: "alfa.x", slug: "alfa" };
const consoleHost: HostContext = { kind: "console", host: "console.x" };
const unknown: HostContext = { kind: "unknown", host: "x" };

describe("isAreaAllowed", () => {
  it("tenant não acessa o console", () => {
    expect(isAreaAllowed(tenant, "/console")).toBe(false);
    expect(isAreaAllowed(tenant, "/app/pessoas")).toBe(true);
    expect(isAreaAllowed(tenant, "/consoles")).toBe(true);
  });

  it("console não acessa áreas de tenant", () => {
    expect(isAreaAllowed(consoleHost, "/app")).toBe(false);
    expect(isAreaAllowed(consoleHost, "/portal/financeiro")).toBe(false);
    expect(isAreaAllowed(consoleHost, "/console")).toBe(true);
  });

  it("host desconhecido não acessa nada", () => {
    expect(isAreaAllowed(unknown, "/login")).toBe(false);
  });
});

describe("caminhos", () => {
  it("classifica protegidos e públicos", () => {
    expect(isProtectedPath("/app")).toBe(true);
    expect(isProtectedPath("/portal/x")).toBe(true);
    expect(isProtectedPath("/application")).toBe(false);
    expect(isPublicPath("/login")).toBe(true);
    expect(isPublicPath("/app")).toBe(false);
  });

  it("página inicial por host", () => {
    expect(homePathFor(consoleHost)).toBe("/console");
    expect(homePathFor(tenant)).toBe("/app");
  });
});

describe("safeNextPath", () => {
  it.each([
    ["/app/pessoas?unidade=1", "/app/pessoas?unidade=1"],
    ["//evil.com", "/app"],
    ["/\\evil.com", "/app"],
    ["https://evil.com", "/app"],
    ["javascript:alert(1)", "/app"],
    ["/app\u0000", "/app"],
    [null, "/app"],
  ])("%s → %s", (candidate, expected) => {
    expect(safeNextPath(candidate, "/app")).toBe(expected);
  });
});
