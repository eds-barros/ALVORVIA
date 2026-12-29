import { describe, expect, it } from "vitest";

import {
  activeNavItemId,
  BACKOFFICE_NAV,
  EMPTY_ACCESS,
  navGroups,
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

describe("navGroups", () => {
  it("agrupa por categoria, com o Início solto no topo", () => {
    const groups = navGroups(BACKOFFICE_NAV);
    expect(groups.map((g) => g.label)).toEqual([
      null,
      "Secretaria",
      "Pedagógico",
      "Financeiro",
      "Almoxarifado",
      "Comunicação",
      "Escola",
      "Acesso e segurança",
    ]);
    expect(groups.flatMap((g) => g.items)).toEqual(BACKOFFICE_NAV);
  });

  it("não cria categoria sem item visível nem agrupa menus curtos", () => {
    const items = visibleNavItems(BACKOFFICE_NAV, {
      modules: new Set(["finance"]),
      permissions: new Set(["finance.discount.approve"]),
    });
    expect(navGroups(items).map((g) => g.label)).toEqual([null, "Financeiro"]);
    expect(navGroups(PORTAL_NAV)).toHaveLength(1);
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
    expect(activeNavItemId(PORTAL_NAV, "/portal/privacidade")).toBe("more");
    expect(activeNavItemId(BACKOFFICE_NAV, "/app/cursos/abc")).toBe("programs");
  });
});
