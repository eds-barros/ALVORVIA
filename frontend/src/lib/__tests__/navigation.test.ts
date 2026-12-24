import { describe, expect, it } from "vitest";

import {
  activeNavItemId,
  BACKOFFICE_NAV,
  EMPTY_ACCESS,
  PORTAL_NAV,
  visibleNavItems,
} from "@/lib/navigation";

describe("visibleNavItems", () => {
  it("sem módulos e permissões mostra só itens livres", () => {
    expect(visibleNavItems(BACKOFFICE_NAV, EMPTY_ACCESS).map((i) => i.id)).toEqual(["home"]);
  });

  it("exige módulo contratado E permissão", () => {
    const onlyPermission = visibleNavItems(BACKOFFICE_NAV, {
      modules: new Set(),
      permissions: new Set(["finance.installment.view"]),
    });
    expect(onlyPermission.map((i) => i.id)).not.toContain("finance");

    const both = visibleNavItems(BACKOFFICE_NAV, {
      modules: new Set(["finance"]),
      permissions: new Set(["finance.installment.view"]),
    });
    expect(both.map((i) => i.id)).toContain("finance");
  });

  it("portal depende só de módulos", () => {
    const items = visibleNavItems(PORTAL_NAV, {
      modules: new Set(["academic"]),
      permissions: new Set(),
    });
    expect(items.map((i) => i.id)).toEqual(["home", "academic", "more"]);
  });
});

describe("activeNavItemId", () => {
  it("escolhe o prefixo mais longo", () => {
    expect(activeNavItemId(BACKOFFICE_NAV, "/app/financeiro/parcelas")).toBe("finance");
    expect(activeNavItemId(BACKOFFICE_NAV, "/app")).toBe("home");
    expect(activeNavItemId(BACKOFFICE_NAV, "/app/financeirox")).toBe("home");
    expect(activeNavItemId(BACKOFFICE_NAV, "/outra")).toBeNull();
  });

  it("considera as rotas relacionadas da seção", () => {
    expect(activeNavItemId(BACKOFFICE_NAV, "/app/matrizes/abc")).toBe("programs");
    expect(activeNavItemId(BACKOFFICE_NAV, "/app/cursos/abc")).toBe("programs");
  });
});
