import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { LoginFlow } from "@/components/auth/login-flow";
import {
  ForgotPasswordForm,
  InvitationForm,
  ResetPasswordForm,
} from "@/components/auth/password-forms";
import { jsonResponse } from "@/test/jwt";

type Route = (body: unknown) => Response | Promise<Response>;

/** `fetch` simulado por rota do BFF; registra os corpos enviados. */
function mockBff(routes: Record<string, Route | Route[]>) {
  const calls: { url: string; body: unknown }[] = [];
  const queues = Object.fromEntries(
    Object.entries(routes).map(([key, value]) => [key, Array.isArray(value) ? [...value] : value]),
  );
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      const body: unknown = init?.body ? JSON.parse(String(init.body)) : undefined;
      calls.push({ url, body });
      const route = queues[url];
      if (!route) throw new Error(`rota não simulada: ${url}`);
      const handler = Array.isArray(route) ? route.shift() : route;
      if (!handler) throw new Error(`sem mais respostas para ${url}`);
      return handler(body);
    }),
  );
  return calls;
}

afterEach(() => vi.unstubAllGlobals());

async function fillCredentials() {
  await userEvent.type(screen.getByLabelText("E-mail ou CPF"), "ana@ex.com");
  await userEvent.type(screen.getByLabelText("Senha"), "segredo-123");
  await userEvent.click(screen.getByRole("button", { name: "Entrar" }));
}

describe("LoginFlow", () => {
  it("credenciais inválidas mostram a mensagem genérica (RN-IAM-002)", async () => {
    mockBff({
      "/api/auth/login": () =>
        jsonResponse({ code: "invalid_credentials", detail: "Credenciais inválidas." }, 401),
    });
    render(<LoginFlow nextPath="/app" onAuthenticated={vi.fn()} />);
    await fillCredentials();
    expect(await screen.findByRole("alert")).toHaveTextContent("E-mail ou senha incorretos.");
  });

  it("campos vazios e falha de rede são tratados sem chamar a API", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => Promise.reject(new TypeError("offline"))),
    );
    render(<LoginFlow nextPath="/app" onAuthenticated={vi.fn()} />);
    await userEvent.click(screen.getByRole("button", { name: "Entrar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Informe o e-mail ou CPF e a senha.",
    );
    expect(fetch).not.toHaveBeenCalled();
    await fillCredentials();
    expect(await screen.findByRole("alert")).toHaveTextContent("Sem conexão");
  });

  it("senha → código MFA → entra no destino", async () => {
    const calls = mockBff({
      "/api/auth/login": () => jsonResponse({ status: "mfa_required" }),
      "/api/auth/mfa-verify": [
        () => jsonResponse({ code: "mfa_invalid_code", detail: "x" }, 401),
        () => jsonResponse({ status: "authenticated", session: {} }),
      ],
    });
    const onAuthenticated = vi.fn();
    render(<LoginFlow nextPath="/app/usuarios" onAuthenticated={onAuthenticated} />);
    await fillCredentials();
    expect(
      await screen.findByRole("heading", { name: "Verificação em duas etapas" }),
    ).toBeInTheDocument();

    await userEvent.type(screen.getByLabelText("Código de 6 dígitos"), "12");
    await userEvent.click(screen.getByRole("button", { name: "Verificar" }));
    expect(screen.getByText("Digite os 6 dígitos mostrados no aplicativo.")).toBeInTheDocument();

    await userEvent.type(screen.getByLabelText("Código de 6 dígitos"), "3456");
    await userEvent.click(screen.getByRole("button", { name: "Verificar" }));
    expect(await screen.findByText(/Código inválido/)).toBeInTheDocument();

    await userEvent.clear(screen.getByLabelText("Código de 6 dígitos"));
    await userEvent.type(screen.getByLabelText("Código de 6 dígitos"), "654321");
    await userEvent.click(screen.getByRole("button", { name: "Verificar" }));
    await vi.waitFor(() => expect(onAuthenticated).toHaveBeenCalledWith("/app/usuarios"));
    expect(calls.at(-1)?.body).toEqual({ code: "654321" });
  });

  it("código de recuperação e pré-autenticação expirada voltam ao início com aviso", async () => {
    mockBff({
      "/api/auth/mfa-verify": () =>
        jsonResponse({ code: "preauth_expired", detail: "Expirou." }, 401),
    });
    render(<LoginFlow nextPath="/app" initialStep={{ name: "mfa" }} onAuthenticated={vi.fn()} />);
    await userEvent.click(screen.getByRole("button", { name: "Usar um código de recuperação" }));
    await userEvent.type(screen.getByLabelText("Código de recuperação"), "ABCD-1234");
    await userEvent.click(screen.getByRole("button", { name: "Verificar" }));
    expect(await screen.findByRole("heading", { name: "Entrar" })).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("Sua verificação expirou");
  });

  it("perfil que exige MFA: configura, mostra os códigos e só conclui após confirmar", async () => {
    mockBff({
      "/api/auth/login": () => jsonResponse({ status: "mfa_setup_required" }),
      "/api/auth/mfa-setup": () =>
        jsonResponse({ secret: "JBSWY3DP", qr: "data:image/svg+xml;base64,PHN2Zy8+" }),
      "/api/auth/mfa-confirm": () =>
        jsonResponse({
          status: "authenticated",
          session: {},
          recovery_codes: ["AAAA-1111", "BBBB-2222"],
        }),
    });
    const onAuthenticated = vi.fn();
    render(<LoginFlow nextPath="/app" onAuthenticated={onAuthenticated} />);
    await fillCredentials();
    expect(await screen.findByRole("img", { name: /QR Code/ })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: /Mostrar chave/ }));
    expect(screen.getByText("JBSWY3DP")).toBeInTheDocument();

    await userEvent.type(screen.getByLabelText("Código de 6 dígitos"), "123456");
    await userEvent.click(screen.getByRole("button", { name: "Continuar" }));
    expect(await screen.findByRole("list", { name: "Códigos de recuperação" })).toHaveTextContent(
      "AAAA-1111",
    );
    const finish = screen.getByRole("button", { name: "Concluir" });
    expect(finish).toBeDisabled();
    await userEvent.click(screen.getByLabelText("Guardei meus códigos"));
    await userEvent.click(finish);
    expect(onAuthenticated).toHaveBeenCalledWith("/app");
  });

  it("escolha de contexto: Console entra aqui, instituição abre o próprio endereço", async () => {
    const calls = mockBff({
      "/api/auth/select": () => jsonResponse({ status: "authenticated", session: {} }),
    });
    const onAuthenticated = vi.fn();
    render(
      <LoginFlow
        nextPath="/console"
        onAuthenticated={onAuthenticated}
        initialStep={{
          name: "select",
          options: [
            { target: "platform", type: "platform", tenant: null, url: null },
            {
              target: "tenant:1",
              type: "tenant",
              tenant: { id: "1", slug: "alfa123", display_name: "Colégio Alfa" },
              url: "https://alfa123.alvorvia.com.br/login",
            },
          ],
        }}
      />,
    );
    expect(screen.getByRole("link", { name: /Colégio Alfa/ })).toHaveAttribute(
      "href",
      "https://alfa123.alvorvia.com.br/login",
    );
    await userEvent.click(screen.getByRole("button", { name: /Console da Plataforma/ }));
    await vi.waitFor(() => expect(onAuthenticated).toHaveBeenCalledWith("/console"));
    expect(calls[0]?.body).toEqual({ target: "platform" });
  });

  it("sem opções de contexto, explica que não há acesso", () => {
    render(
      <LoginFlow
        nextPath="/app"
        initialStep={{ name: "select", options: [] }}
        onAuthenticated={vi.fn()}
      />,
    );
    expect(screen.getByText("Nenhum acesso disponível")).toBeInTheDocument();
  });
});

describe("formulários de senha", () => {
  it("recuperação mostra a mesma confirmação, exista a conta ou não", async () => {
    mockBff({ "/api/auth/password-forgot": () => jsonResponse({ status: "accepted" }) });
    render(<ForgotPasswordForm />);
    await userEvent.click(screen.getByRole("button", { name: "Enviar link" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Informe o e-mail ou CPF.");
    await userEvent.type(screen.getByLabelText("E-mail ou CPF"), "ana@ex.com");
    await userEvent.click(screen.getByRole("button", { name: "Enviar link" }));
    expect(await screen.findByText("Verifique seu e-mail")).toBeInTheDocument();
  });

  it("redefinição confere a confirmação e trata link expirado", async () => {
    mockBff({
      "/api/auth/password-reset": () =>
        jsonResponse({ code: "token_expired", detail: "Expirado." }, 422),
    });
    render(<ResetPasswordForm uid="u" token="t" />);
    await userEvent.type(screen.getByLabelText("Nova senha"), "curta");
    await userEvent.click(screen.getByRole("button", { name: "Salvar nova senha" }));
    expect(screen.getByText("A senha precisa ter ao menos 10 caracteres.")).toBeInTheDocument();

    await userEvent.clear(screen.getByLabelText("Nova senha"));
    await userEvent.type(screen.getByLabelText("Nova senha"), "senha-nova-forte");
    await userEvent.type(screen.getByLabelText("Confirme a nova senha"), "outra-senha-xyz");
    await userEvent.click(screen.getByRole("button", { name: "Salvar nova senha" }));
    expect(screen.getByText("As senhas não conferem.")).toBeInTheDocument();

    await userEvent.clear(screen.getByLabelText("Confirme a nova senha"));
    await userEvent.type(screen.getByLabelText("Confirme a nova senha"), "senha-nova-forte");
    await userEvent.click(screen.getByRole("button", { name: "Salvar nova senha" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Este link expirou");
  });

  it("convite mostra o erro da política de senha no campo", async () => {
    const calls = mockBff({
      "/api/auth/invitation-accept": [
        () =>
          jsonResponse(
            {
              code: "weak_password",
              detail: "Fraca.",
              errors: { password: ["Senha muito comum."] },
            },
            422,
          ),
        () => jsonResponse({ status: "done" }),
      ],
    });
    render(<InvitationForm token="tok" />);
    await userEvent.type(screen.getByLabelText(/Como prefere ser chamado/), "Ana");
    await userEvent.type(screen.getByLabelText("Nova senha"), "1234567890");
    await userEvent.type(screen.getByLabelText("Confirme a nova senha"), "1234567890");
    await userEvent.click(screen.getByRole("button", { name: "Aceitar convite" }));
    expect(await screen.findByText("Senha muito comum.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Aceitar convite" }));
    expect(await screen.findByText("Convite aceito")).toBeInTheDocument();
    expect(calls[0]?.body).toEqual({ token: "tok", password: "1234567890", display_name: "Ana" });
  });
});
