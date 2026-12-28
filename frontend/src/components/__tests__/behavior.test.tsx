import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { AppShell } from "@/components/layout/app-shell";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { BACKOFFICE_NAV, PORTAL_NAV } from "@/lib/navigation";

describe("Button", () => {
  it("carregando: desabilita e marca aria-busy", () => {
    render(<Button loading>Salvar</Button>);
    const button = screen.getByRole("button", { name: "Salvar" });
    expect(button).toBeDisabled();
    expect(button).toHaveAttribute("aria-busy", "true");
    expect(button).toHaveAttribute("type", "button");
  });
});

describe("Field", () => {
  it("liga rótulo, ajuda e erro ao controle", () => {
    render(
      <Field id="cpf" label="CPF" hint="Somente números" error="CPF inválido">
        {(control) => <Input {...control} />}
      </Field>,
    );
    const input = screen.getByLabelText("CPF");
    expect(input).toHaveAttribute("aria-invalid", "true");
    expect(input).toHaveAttribute("aria-required", "true");
    expect(input).toHaveAccessibleDescription("Somente números CPF inválido");
  });

  it("campo opcional é marcado no rótulo e não é obrigatório", () => {
    render(
      <Field id="apelido" label="Nome social" optional>
        {(control) => <Input {...control} />}
      </Field>,
    );
    expect(screen.getByLabelText("Nome social (opcional)")).not.toHaveAttribute("aria-required");
  });
});

describe("ConfirmDialog", () => {
  it("mostra a consequência e confirma", async () => {
    const onConfirm = vi.fn();
    render(
      <ConfirmDialog
        open
        onOpenChange={() => undefined}
        title="Cancelar matrícula?"
        consequence="As parcelas futuras serão canceladas."
        confirmLabel="Cancelar matrícula"
        onConfirm={onConfirm}
      />,
    );
    expect(screen.getByRole("alertdialog")).toHaveAccessibleDescription(
      "As parcelas futuras serão canceladas.",
    );
    await userEvent.click(screen.getByRole("button", { name: "Cancelar matrícula" }));
    expect(onConfirm).toHaveBeenCalledOnce();
  });
});

describe("AppShell", () => {
  it("marca o item ativo e recolhe o menu", async () => {
    render(
      <AppShell
        institutionName="Colégio Alfa"
        navItems={BACKOFFICE_NAV}
        pathname="/app/financeiro/parcelas"
      >
        conteúdo
      </AppShell>,
    );
    const nav = screen.getByRole("navigation", { name: "Menu principal" });
    expect(nav.querySelector('[aria-current="page"]')).toHaveTextContent("Parcelas e cobranças");
    const group = screen.getByRole("button", { name: "Financeiro" });
    expect(group).toHaveAttribute("aria-expanded", "true");
    await userEvent.click(group);
    expect(group).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("link", { name: "Parcelas e cobranças" })).toBeNull();
    expect(screen.getByRole("link", { name: "Pessoas" })).toBeInTheDocument();
    const toggle = screen.getByRole("button", { name: "Recolher menu" });
    await userEvent.click(toggle);
    expect(screen.getByRole("button", { name: "Expandir menu" })).toHaveAttribute(
      "aria-expanded",
      "false",
    );
    expect(screen.getByRole("main")).toHaveAttribute("id", "conteudo");
    expect(screen.getByRole("link", { name: "Pular para o conteúdo" })).toHaveAttribute(
      "href",
      "#conteudo",
    );
  });

  it("mostra o logotipo no topo do menu lateral, fora da área que rola", () => {
    render(
      <AppShell
        institutionName="Colégio Alfa"
        logoUrl="/logo.png"
        navItems={BACKOFFICE_NAV}
        pathname="/app"
      >
        conteúdo
      </AppShell>,
    );
    const logo = screen.getByRole("img", { name: "Colégio Alfa" });
    expect(logo.closest("#menu-lateral")).not.toBeNull();
    const nav = screen.getByRole("navigation", { name: "Menu principal" });
    expect(nav.parentElement).not.toContainElement(logo);
  });

  it("sem logotipo, o topo do menu mostra o nome da escola", () => {
    render(
      <AppShell institutionName="Colégio Alfa" navItems={BACKOFFICE_NAV} pathname="/app">
        conteúdo
      </AppShell>,
    );
    expect(document.getElementById("menu-lateral")).toHaveTextContent("Colégio Alfa");
  });

  it("portal usa barra inferior sem menu lateral", () => {
    render(
      <AppShell
        institutionName="Colégio Alfa"
        navItems={PORTAL_NAV}
        pathname="/portal"
        navigation="bottom"
      >
        conteúdo
      </AppShell>,
    );
    expect(screen.getByRole("navigation", { name: "Navegação principal" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Recolher menu" })).toBeNull();
  });
});

describe("tema e zebrado", () => {
  it("seletor de tema troca para escuro e marca a opção escolhida", async () => {
    const { ThemeToggle } = await import("@/components/theme/theme-toggle");
    const { ThemeProvider } = await import("@/components/theme/theme-provider");
    const user = userEvent.setup();
    render(
      <ThemeProvider initialTheme="system">
        <ThemeToggle />
      </ThemeProvider>,
    );
    await user.click(screen.getByRole("button", { name: "Tema: Automático (sistema)" }));
    await user.click(screen.getByRole("menuitemradio", { name: "Escuro" }));
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(screen.getByRole("button", { name: "Tema: Escuro" })).toBeInTheDocument();
    delete document.documentElement.dataset.theme;
  });

  it("corpo da tabela aplica o zebrado nas linhas pares", async () => {
    const { Table, TBody, Td } = await import("@/components/ui/table");
    render(
      <Table caption="Teste">
        <TBody>
          <tr>
            <Td>1</Td>
          </tr>
          <tr>
            <Td>2</Td>
          </tr>
        </TBody>
      </Table>,
    );
    expect(screen.getByText("1").closest("tbody")?.className).toContain(
      "[&>tr:nth-child(even)]:bg-surface-stripe",
    );
  });
});
