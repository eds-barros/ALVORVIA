import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { InviteUserDialog } from "@/components/access/invite-user-dialog";
import { AssignRoleForm, MemberStatusActions } from "@/components/access/member-actions";
import { groupPermissions, RoleForm } from "@/components/access/role-form";
import { GrantSupportForm } from "@/components/access/support-grants";
import { AuditTrail, cursorOf } from "@/components/audit/audit-trail";
import { ChangePasswordCard, SessionsCard } from "@/components/auth/account-security";
import { CreateInvoiceForm } from "@/components/console/invoices";
import { TenantStatusActions } from "@/components/console/tenant-actions";
import { TenantModules } from "@/components/console/tenant-modules";
import { jsonResponse } from "@/test/jwt";
import { routerMock } from "@/test/mocks/next-navigation";

const calls: { url: string; method: string; body: unknown }[] = [];

function stubFetch(handler: (url: string, method: string) => Response = () => jsonResponse({})) {
  calls.length = 0;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      const method = init?.method ?? "GET";
      calls.push({ url, method, body: init?.body ? JSON.parse(String(init.body)) : undefined });
      return handler(url, method);
    }),
  );
}

beforeEach(() => {
  vi.spyOn(routerMock, "refresh");
  vi.spyOn(routerMock, "push");
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const CATALOG = [
  {
    code: "audit.entry.view",
    module: "audit",
    description: "Consultar a trilha",
    is_sensitive: true,
  },
  { code: "access.user.view", module: "access", description: "Consultar usuários" },
  { code: "access.role.view", module: "access", description: "Consultar perfis" },
];

describe("usuários", () => {
  it("convite envia nome, e-mail e perfil e recarrega a lista", async () => {
    stubFetch(() => jsonResponse({}, 201));
    render(<InviteUserDialog roles={[{ code: "secretary", name: "Secretaria" }]} />);
    await userEvent.click(screen.getByRole("button", { name: "Convidar usuário" }));
    const dialog = screen.getByRole("dialog");
    await userEvent.type(within(dialog).getByLabelText("Nome"), "Bia");
    await userEvent.type(within(dialog).getByLabelText("E-mail"), "bia@ex.com");
    await userEvent.click(within(dialog).getByRole("button", { name: "Enviar convite" }));
    await vi.waitFor(() => expect(routerMock.refresh).toHaveBeenCalled());
    expect(calls[0]).toEqual({
      url: "/api/bff/access/users",
      method: "POST",
      body: { email: "bia@ex.com", display_name: "Bia", roles: [{ role: "secretary" }] },
    });
  });

  it("erro por campo aparece junto do campo", async () => {
    stubFetch(() =>
      jsonResponse(
        { code: "membership_exists", detail: "Já existe.", errors: { email: ["Já tem acesso."] } },
        409,
      ),
    );
    render(<InviteUserDialog roles={[{ code: "admin", name: "Administrador" }]} />);
    await userEvent.click(screen.getByRole("button", { name: "Convidar usuário" }));
    await userEvent.click(screen.getByRole("button", { name: "Enviar convite" }));
    expect(await screen.findByText("Já tem acesso.")).toBeInTheDocument();
  });

  it("suspensão pede confirmação com a consequência e chama a API", async () => {
    stubFetch(() => new Response(null, { status: 204 }));
    render(<MemberStatusActions userId="u1" status="active" />);
    expect(screen.queryByRole("button", { name: "Reativar acesso" })).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Suspender acesso" }));
    const dialog = screen.getByRole("alertdialog");
    expect(dialog).toHaveTextContent("As sessões abertas são encerradas na hora");
    await userEvent.click(within(dialog).getByRole("button", { name: "Suspender acesso" }));
    await vi.waitFor(() => expect(calls).toHaveLength(1));
    expect(calls[0]).toMatchObject({
      url: "/api/bff/access/users/u1/status",
      body: { status: "suspended" },
    });
  });

  it("convite pendente pode ser reenviado", async () => {
    stubFetch(() => new Response(null, { status: 202 }));
    render(<MemberStatusActions userId="u2" status="invited" />);
    await userEvent.click(screen.getByRole("button", { name: "Reenviar convite" }));
    expect(await screen.findByText("Convite reenviado.")).toBeInTheDocument();
  });

  it("atribuição de perfil mostra o erro da API (ex.: autoatribuição)", async () => {
    stubFetch(() =>
      jsonResponse(
        { code: "cannot_grant_permission", detail: "Sem permissão para conceder." },
        403,
      ),
    );
    render(<AssignRoleForm userId="u1" roles={[{ code: "teacher", name: "Professor" }]} />);
    await userEvent.click(screen.getByRole("button", { name: "Atribuir perfil" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Sem permissão para conceder.");
    expect(calls[0]?.body).toEqual({ role: "teacher" });
  });

  it("sessão encerrada (401) leva ao login", async () => {
    stubFetch(() => jsonResponse({ code: "session_revoked", detail: "x" }, 401));
    const assign = vi.fn();
    vi.stubGlobal("location", {
      ...window.location,
      assign,
      pathname: "/app/usuarios/u1",
      search: "",
    });
    render(<AssignRoleForm userId="u1" roles={[{ code: "teacher", name: "Professor" }]} />);
    await userEvent.click(screen.getByRole("button", { name: "Atribuir perfil" }));
    await vi.waitFor(() =>
      expect(assign).toHaveBeenCalledWith("/login?next=%2Fapp%2Fusuarios%2Fu1"),
    );
  });
});

describe("perfis", () => {
  it("agrupa o catálogo por módulo", () => {
    expect(groupPermissions(CATALOG).map(([module, items]) => [module, items.length])).toEqual([
      ["access", 2],
      ["audit", 1],
    ]);
  });

  it("cria perfil com as permissões marcadas e abre o detalhe", async () => {
    stubFetch(() => jsonResponse({ id: "r1" }, 201));
    render(<RoleForm catalog={CATALOG} />);
    await userEvent.type(screen.getByLabelText("Nome"), "Coordenação");
    await userEvent.type(screen.getByLabelText("Código"), "coordenacao");
    await userEvent.click(screen.getByLabelText(/Consultar usuários/));
    await userEvent.click(screen.getByLabelText(/Exigir verificação/));
    await userEvent.click(screen.getByRole("button", { name: "Criar perfil" }));
    await vi.waitFor(() => expect(routerMock.push).toHaveBeenCalledWith("/app/perfis/r1"));
    expect(calls[0]?.body).toEqual({
      code: "coordenacao",
      name: "Coordenação",
      description: "",
      requires_mfa: true,
      permissions: ["access.user.view"],
    });
  });

  it("perfil padrão é somente leitura", () => {
    render(
      <RoleForm
        catalog={CATALOG}
        readOnly
        initial={{
          id: "r0",
          code: "admin",
          name: "Administrador",
          description: "",
          requires_mfa: true,
          permissions: [],
        }}
      />,
    );
    expect(screen.getByLabelText("Nome")).toBeDisabled();
    expect(screen.queryByRole("button", { name: /Salvar|Excluir/ })).toBeNull();
  });

  it("exclusão de perfil em uso mostra o motivo", async () => {
    stubFetch(() => jsonResponse({ code: "role_in_use", detail: "Perfil em uso." }, 409));
    render(
      <RoleForm
        catalog={CATALOG}
        initial={{
          id: "r2",
          code: "x",
          name: "X",
          description: "",
          requires_mfa: false,
          permissions: [],
        }}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Excluir perfil" }));
    await userEvent.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Excluir perfil" }),
    );
    expect(await screen.findByText("Perfil em uso.")).toBeInTheDocument();
  });
});

describe("suporte e conta", () => {
  it("autorização do suporte converte o horário de Brasília", async () => {
    stubFetch(() => jsonResponse({}, 201));
    render(<GrantSupportForm maxHours={72} />);
    await userEvent.click(screen.getByRole("button", { name: "Autorizar acesso" }));
    expect(screen.getByText("Informe data e hora.")).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("E-mail do atendente"), "sup@alvorvia.com.br");
    await userEvent.type(screen.getByLabelText("Número do chamado"), "CH-1");
    await userEvent.type(screen.getByLabelText("Acesso até"), "2026-12-20T18:00");
    await userEvent.click(screen.getByRole("button", { name: "Autorizar acesso" }));
    await vi.waitFor(() => expect(calls).toHaveLength(1));
    expect(calls[0]?.body).toEqual({
      support_email: "sup@alvorvia.com.br",
      ticket_reference: "CH-1",
      expires_at: "2026-12-20T18:00:00-03:00",
    });
  });

  it("troca de senha encerra a sessão e volta ao login", async () => {
    stubFetch((url) =>
      url.endsWith("password/change")
        ? new Response(null, { status: 204 })
        : new Response(null, { status: 204 }),
    );
    const assign = vi.fn();
    vi.stubGlobal("location", { ...window.location, assign });
    render(<ChangePasswordCard />);
    await userEvent.type(screen.getByLabelText("Senha atual"), "antiga-senha-1");
    await userEvent.type(screen.getByLabelText("Nova senha"), "nova-senha-123");
    await userEvent.type(screen.getByLabelText("Confirme a nova senha"), "nova-senha-123");
    await userEvent.click(screen.getByRole("button", { name: "Alterar senha" }));
    await vi.waitFor(() => expect(assign).toHaveBeenCalledWith("/login"));
    expect(calls.map((c) => c.url)).toEqual(["/api/bff/auth/password/change", "/api/auth/logout"]);
  });

  it("senha atual errada aparece no campo", async () => {
    stubFetch(() => jsonResponse({ code: "invalid_current_password", detail: "x" }, 422));
    render(<ChangePasswordCard />);
    await userEvent.type(screen.getByLabelText("Senha atual"), "errada-123456");
    await userEvent.type(screen.getByLabelText("Nova senha"), "nova-senha-123");
    await userEvent.type(screen.getByLabelText("Confirme a nova senha"), "nova-senha-123");
    await userEvent.click(screen.getByRole("button", { name: "Alterar senha" }));
    expect(await screen.findByText("Senha atual incorreta.")).toBeInTheDocument();
  });

  it("sair de todos os aparelhos pede confirmação", async () => {
    stubFetch(() => new Response(null, { status: 204 }));
    const assign = vi.fn();
    vi.stubGlobal("location", { ...window.location, assign });
    render(<SessionsCard />);
    await userEvent.click(screen.getByRole("button", { name: "Sair de todos os aparelhos" }));
    await userEvent.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Sair de todos" }),
    );
    await vi.waitFor(() => expect(assign).toHaveBeenCalledWith("/login"));
    expect(calls[0]?.url).toBe("/api/auth/logout-all");
  });
});

describe("Console", () => {
  it("cancelamento exige justificativa e data de retenção", async () => {
    stubFetch(() => jsonResponse({}));
    render(<TenantStatusActions tenantId="t1" status="active" />);
    await userEvent.click(screen.getByRole("button", { name: "Cancelar contrato" }));
    const dialog = screen.getByRole("alertdialog");
    await userEvent.type(within(dialog).getByLabelText("Justificativa"), "Fim do contrato");
    await userEvent.type(within(dialog).getByLabelText("Reter os dados até"), "2027-12-31");
    await userEvent.click(within(dialog).getByRole("button", { name: "Cancelar contrato" }));
    await vi.waitFor(() => expect(calls).toHaveLength(1));
    expect(calls[0]?.body).toEqual({
      status: "cancelled",
      reason: "Fim do contrato",
      data_retention_until: "2027-12-31",
    });
  });

  it("instituição cancelada não oferece ações", () => {
    const { container } = render(<TenantStatusActions tenantId="t1" status="cancelled" />);
    expect(container).toBeEmptyDOMElement();
  });

  it("exceção de módulo: seguir o plano envia enabled nulo", async () => {
    stubFetch(() => new Response(null, { status: 204 }));
    render(
      <TenantModules
        tenantId="t1"
        canManage
        rows={[
          {
            code: "core",
            name: "Núcleo",
            is_core: true,
            inPlan: true,
            effective: true,
            override: null,
            reason: "",
          },
          {
            code: "finance",
            name: "Financeiro",
            is_core: false,
            inPlan: false,
            effective: true,
            override: true,
            reason: "x",
          },
        ]}
      />,
    );
    expect(screen.getByText("Sempre incluído")).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText("Regra do módulo Financeiro"), "plan");
    await userEvent.click(screen.getByRole("button", { name: "Salvar" }));
    await vi.waitFor(() => expect(calls).toHaveLength(1));
    expect(calls[0]).toMatchObject({
      url: "/api/bff/platform/tenants/t1/modules/finance",
      method: "PUT",
      body: { enabled: null },
    });
  });

  it("fatura manual usa o primeiro dia do mês e ponto decimal", async () => {
    stubFetch(() => jsonResponse({}, 201));
    render(<CreateInvoiceForm tenantId="t1" />);
    await userEvent.type(screen.getByLabelText("Mês de referência"), "2026-12");
    await userEvent.type(screen.getByLabelText("Valor (R$)"), "1500,50");
    await userEvent.type(screen.getByLabelText("Alunos ativos"), "812");
    await userEvent.type(screen.getByLabelText("Vencimento"), "2027-01-10");
    await userEvent.click(screen.getByRole("button", { name: "Registrar fatura" }));
    await vi.waitFor(() => expect(calls).toHaveLength(1));
    expect(calls[0]?.body).toEqual({
      reference_month: "2026-12-01",
      amount: "1500.50",
      active_students_snapshot: 812,
      due_date: "2027-01-10",
      notes: "",
    });
  });
});

describe("auditoria", () => {
  it("extrai o cursor e monta a paginação preservando os filtros", () => {
    expect(cursorOf("http://api/x/?cursor=abc%3D&page_size=50")).toBe("abc=");
    expect(cursorOf("não é url")).toBeNull();
    render(
      <AuditTrail
        basePath="/app/auditoria"
        exportHref="/api/bff/audit/entries/export?action=login"
        filters={{ from: "", to: "", action: "login", outcome: "", entity_type: "", actor_id: "" }}
        page={{
          next: "http://api/audit/entries/?cursor=c2",
          previous: null,
          results: [
            {
              id: "e1",
              occurred_at: "2026-12-18T15:30:00Z",
              actor_id: "0b9a2f00-0000-4000-8000-000000000001",
              actor_type: "user",
              action: "login",
              outcome: "success",
              entity_type: "identity.User",
              changes: { status: ["invited", "active"] },
              ip_address: "200.1.1.1",
            },
          ],
        }}
      />,
    );
    expect(screen.getByRole("link", { name: "Mais antigos" })).toHaveAttribute(
      "href",
      "/app/auditoria?action=login&cursor=c2",
    );
    expect(screen.getByRole("link", { name: /Exportar CSV/ })).toHaveAttribute(
      "href",
      "/api/bff/audit/entries/export?action=login",
    );
    expect(screen.getByRole("cell", { name: "Login" })).toBeInTheDocument();
    expect(screen.getByText("0b9a2f00")).toBeInTheDocument();
  });
});
