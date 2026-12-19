import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { RevokeSupportButton } from "@/components/access/support-grants";
import { AccountPage } from "@/components/auth/account-page";
import { MfaCard } from "@/components/auth/account-security";
import { MfaSetup } from "@/components/auth/mfa-setup";
import { InvoiceStatusButtons } from "@/components/console/invoices";
import { PlanModulesDialog } from "@/components/console/plan-modules";
import { RetryProvisioningForm } from "@/components/console/tenant-actions";
import { TenantCreateForm } from "@/components/console/tenant-create-form";
import { RoutedShell } from "@/components/layout/routed-shell";
import { UserMenu } from "@/components/layout/user-menu";
import { jsonResponse } from "@/test/jwt";
import { routerMock } from "@/test/mocks/next-navigation";

const calls: { url: string; body: unknown }[] = [];

function stubFetch(handler: (url: string) => Response | Promise<Response>) {
  calls.length = 0;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      calls.push({ url, body: init?.body ? JSON.parse(String(init.body)) : undefined });
      return handler(url);
    }),
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("Console: planos, faturas e provisionamento", () => {
  it("módulos do plano: núcleo fica fixo e o restante é enviado", async () => {
    stubFetch(() => jsonResponse({}));
    vi.spyOn(routerMock, "refresh");
    render(
      <PlanModulesDialog
        planId="p1"
        planName="Faixa 1"
        selected={["finance"]}
        modules={[
          { code: "core", name: "Núcleo", is_core: true },
          { code: "finance", name: "Financeiro", is_core: false },
          { code: "portal", name: "Portal", is_core: false },
        ]}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Editar módulos" }));
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByLabelText(/Núcleo/)).toBeDisabled();
    await userEvent.click(within(dialog).getByLabelText("Portal"));
    await userEvent.click(within(dialog).getByRole("button", { name: "Salvar módulos" }));
    await vi.waitFor(() => expect(routerMock.refresh).toHaveBeenCalled());
    expect(calls[0]).toEqual({
      url: "/api/bff/platform/plans/p1/modules",
      body: { modules: ["finance", "portal"] },
    });
  });

  it("dependência não atendida aparece no diálogo", async () => {
    stubFetch(() =>
      jsonResponse({ code: "module_dependency_missing", detail: "Depende de matrícula." }, 422),
    );
    render(
      <PlanModulesDialog
        planId="p1"
        planName="Faixa 1"
        selected={[]}
        modules={[{ code: "academic", name: "Acadêmico", is_core: false }]}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Editar módulos" }));
    await userEvent.click(screen.getByRole("button", { name: "Salvar módulos" }));
    expect(await screen.findByText("Depende de matrícula.")).toBeInTheDocument();
  });

  it("baixa e cancelamento de fatura pedem confirmação", async () => {
    stubFetch(() => jsonResponse({}));
    render(<InvoiceStatusButtons tenantId="t1" invoiceId="i1" />);
    await userEvent.click(screen.getByRole("button", { name: "Registrar pagamento" }));
    await userEvent.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Registrar pagamento" }),
    );
    await vi.waitFor(() => expect(calls).toHaveLength(1));
    expect(calls[0]).toEqual({
      url: "/api/bff/platform/tenants/t1/invoices/i1/status",
      body: { status: "paid" },
    });
    await userEvent.click(screen.getByRole("button", { name: "Cancelar" }));
    expect(screen.getByRole("alertdialog")).toHaveTextContent("Não pode ser desfeito");
  });

  it("nova tentativa de provisionamento envia o administrador", async () => {
    stubFetch(() => jsonResponse({}, 202));
    render(<RetryProvisioningForm tenantId="t9" />);
    await userEvent.type(screen.getByLabelText("Nome do administrador"), "Ana");
    await userEvent.type(screen.getByLabelText("E-mail do administrador"), "ana@ex.com");
    await userEvent.click(screen.getByRole("button", { name: "Tentar provisionar de novo" }));
    await vi.waitFor(() => expect(calls).toHaveLength(1));
    expect(calls[0]?.body).toEqual({ admin_name: "Ana", admin_email: "ana@ex.com" });
  });

  it("provisionamento normaliza o subdomínio e abre o detalhe", async () => {
    stubFetch(() => jsonResponse({ id: "t-new" }, 202));
    vi.spyOn(routerMock, "push");
    render(
      <TenantCreateForm
        baseDomain="alvorvia.com.br"
        plans={[{ code: "faixa1", name: "Faixa 1", max_active_students: 300 }]}
      />,
    );
    await userEvent.type(screen.getByLabelText("Subdomínio"), "Colégio Alfa!");
    expect(screen.getByLabelText("Subdomínio")).toHaveValue("colgioalfa");
    expect(screen.getByText(/colgioalfa\.alvorvia\.com\.br/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Provisionar instituição" }));
    await vi.waitFor(() =>
      expect(routerMock.push).toHaveBeenCalledWith("/console/instituicoes/t-new"),
    );
    expect(calls[0]?.body).toMatchObject({ slug: "colgioalfa", plan: "faixa1" });
  });

  it("erros por campo do provisionamento aparecem nos campos", async () => {
    stubFetch(() =>
      jsonResponse(
        { code: "validation_error", detail: "x", errors: { cnpj: ["CNPJ inválido."] } },
        422,
      ),
    );
    render(<TenantCreateForm baseDomain="alvorvia.com.br" plans={[]} />);
    await userEvent.click(screen.getByRole("button", { name: "Provisionar instituição" }));
    expect(await screen.findByText("CNPJ inválido.")).toBeInTheDocument();
  });
});

describe("suporte, MFA e menu", () => {
  it("revogação do suporte pede confirmação", async () => {
    stubFetch(() => new Response(null, { status: 204 }));
    render(<RevokeSupportButton grantId="g1" name="Carlos" />);
    await userEvent.click(screen.getByRole("button", { name: "Revogar" }));
    await userEvent.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Revogar acesso" }),
    );
    await vi.waitFor(() => expect(calls[0]?.url).toBe("/api/bff/access/support-grants/g1/revoke"));
  });

  it("falha ao iniciar a configuração do MFA é exibida", async () => {
    stubFetch(() => jsonResponse({ code: "mfa_already_enabled", detail: "Já ativo." }, 409));
    render(<MfaSetup required={false} onConfirmed={vi.fn()} />);
    expect(await screen.findByText("Já ativo.")).toBeInTheDocument();
    expect(screen.getByText(/Recomendado/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Continuar" })).toBeDisabled();
  });

  it("pré-autenticação perdida na configuração reinicia o fluxo", async () => {
    stubFetch(() => jsonResponse({ code: "preauth_expired", detail: "x" }, 401));
    const onFatalError = vi.fn();
    render(<MfaSetup required onConfirmed={vi.fn()} onFatalError={onFatalError} />);
    await vi.waitFor(() => expect(onFatalError).toHaveBeenCalled());
  });

  it("código errado na confirmação não reinicia o fluxo", async () => {
    stubFetch(() => jsonResponse({ code: "mfa_invalid_code", detail: "x" }, 401));
    const onFatalError = vi.fn();
    render(
      <MfaSetup
        required
        onConfirmed={vi.fn()}
        onFatalError={onFatalError}
        initialData={{ secret: "S", qr: "data:image/svg+xml;base64,PHN2Zy8+" }}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Continuar" }));
    expect(screen.getByText("Digite os 6 dígitos mostrados no aplicativo.")).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("Código de 6 dígitos"), "123456");
    await userEvent.click(screen.getByRole("button", { name: "Continuar" }));
    expect(await screen.findByText(/Código inválido/)).toBeInTheDocument();
    expect(onFatalError).not.toHaveBeenCalled();
  });

  it("ativação opcional na conta mostra os códigos e volta ao estado ativo", async () => {
    stubFetch((url) =>
      url.endsWith("mfa-setup")
        ? jsonResponse({ secret: "S", qr: "data:image/svg+xml;base64,PHN2Zy8+" })
        : jsonResponse({ status: "mfa_enabled", recovery_codes: ["AAAA-1111"] }),
    );
    vi.spyOn(routerMock, "refresh");
    render(<MfaCard enabled={false} />);
    await userEvent.click(
      screen.getByRole("button", { name: "Ativar verificação em duas etapas" }),
    );
    await screen.findByRole("img", { name: /QR Code/ });
    await userEvent.type(screen.getByLabelText("Código de 6 dígitos"), "123456");
    await userEvent.click(screen.getByRole("button", { name: "Continuar" }));
    await userEvent.click(await screen.findByLabelText("Guardei meus códigos"));
    await userEvent.click(screen.getByRole("button", { name: "Concluir" }));
    expect(routerMock.refresh).toHaveBeenCalled();
  });

  it("página da conta mostra o e-mail e o MFA ativo", () => {
    render(
      <AccountPage
        session={{
          user: { id: "u1", display_name: "Ana", email: "ana@ex.com", has_mfa: true },
          context: "tenant",
          tenant: null,
          amr: ["pwd", "otp"],
        }}
      />,
    );
    expect(screen.getByText("ana@ex.com")).toBeInTheDocument();
    expect(screen.getByText("Ativa")).toBeInTheDocument();
  });

  it("menu do usuário leva à conta e encerra a sessão", async () => {
    stubFetch(() => new Response(null, { status: 204 }));
    const onSignedOut = vi.fn();
    render(<UserMenu displayName="Ana" accountHref="/app/conta" onSignedOut={onSignedOut} />);
    await userEvent.click(screen.getByRole("button", { name: "Ana" }));
    expect(await screen.findByRole("menuitem", { name: "Minha conta" })).toHaveAttribute(
      "href",
      "/app/conta",
    );
    await userEvent.click(screen.getByRole("menuitem", { name: "Sair" }));
    await vi.waitFor(() => expect(onSignedOut).toHaveBeenCalled());
    expect(calls[0]?.url).toBe("/api/auth/logout");
  });

  it("shell roteado usa o caminho atual", () => {
    render(
      <RoutedShell institutionName="Colégio" navItems={[]}>
        conteúdo
      </RoutedShell>,
    );
    expect(screen.getByText("conteúdo")).toBeInTheDocument();
  });
});
