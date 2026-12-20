import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  AnnouncementActions,
  AnnouncementFormDialog,
  InboxItemActions,
  PreferencesForm,
  TemplateFormDialog,
} from "@/components/communication/announcements";
import type { components } from "@/lib/api/schema";
import {
  announcementStatus,
  audienceSummary,
  categoryLabel,
  channelLabel,
} from "@/lib/communication";
import { axeViolations, formatViolations } from "@/test/axe";
import { jsonResponse } from "@/test/jwt";
import { routerMock } from "@/test/mocks/next-navigation";

type S = components["schemas"];

const calls: { url: string; method: string; body: unknown }[] = [];

function stubFetch(handler: (url: string, method: string) => Response = () => jsonResponse({})) {
  calls.length = 0;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      const method = init?.method ?? "GET";
      const raw = init?.body;
      calls.push({ url, method, body: typeof raw === "string" ? JSON.parse(raw) : raw });
      return handler(url, method);
    }),
  );
}

const problem = (status: number, code: string, detail: string, errors = {}) =>
  jsonResponse({ type: "about:blank", title: "Erro", status, code, detail, errors }, status);

beforeEach(() => {
  vi.spyOn(routerMock, "refresh");
  vi.spyOn(routerMock, "push");
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const OPTIONS: S["AudienceOptions"] = {
  units: [
    { id: "u1", name: "Sede" },
    { id: "u2", name: "Filial" },
  ],
  roles: [
    { id: "teacher", name: "Professor" },
    { id: "secretary", name: "Secretaria" },
  ],
  class_groups: [{ id: "g1", unit_id: "u1", name: "5º A" }],
};

const DRAFT: S["Announcement"] = {
  id: "a1",
  title: "Reunião",
  body: "Sexta às 14h",
  status: "draft",
  unit_ids: ["u1"],
  unit_names: ["Sede"],
  role_codes: ["teacher"],
  class_group_ids: [],
  requires_ack: true,
  send_email: true,
  expires_on: null,
  published_at: null,
  recipients_total: 0,
  read_total: 0,
  ack_total: 0,
  created_at: "2026-12-20T10:00:00Z",
};

const ITEM: S["InboxItem"] = {
  id: "a1",
  title: "Reunião",
  body: "Sexta",
  published_at: "2026-12-20T10:00:00Z",
  requires_ack: true,
  read_at: null,
  acknowledged_at: null,
};

describe("communication labels", () => {
  it("maps status, channels and the audience summary", () => {
    expect(announcementStatus("published")).toEqual({ label: "Publicado", tone: "success" });
    expect(announcementStatus("x").label).toBe("x");
    expect(channelLabel("email")).toBe("E-mail");
    expect(channelLabel("sms")).toBe("sms");
    expect(categoryLabel("announcement")).toBe("Comunicados");
    expect(categoryLabel("other")).toBe("other");
    expect(audienceSummary(DRAFT, { teacher: "Professor" })).toBe("Sede · Professor");
    expect(
      audienceSummary({ unit_names: [], role_codes: ["x"], class_group_ids: ["g1"] }, {}),
    ).toBe("Todas as unidades · x · 1 turma(s)");
    expect(audienceSummary({ unit_names: [], role_codes: [], class_group_ids: [] }, {})).toBe(
      "Todas as unidades · todos os perfis",
    );
  });
});

describe("announcement form", () => {
  it("creates a draft with the chosen audience and opens it", async () => {
    stubFetch(() => jsonResponse({ ...DRAFT, id: "new" }, 201));
    const { container } = render(<AnnouncementFormDialog options={OPTIONS} />);
    await userEvent.click(screen.getByRole("button", { name: "Novo comunicado" }));
    expect(formatViolations(await axeViolations(container.ownerDocument.body))).toBe("");
    expect(screen.getByLabelText("5º A (Sede)")).toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("Título"), "Reunião");
    await userEvent.type(screen.getByLabelText("Texto"), "Sexta às 14h");
    await userEvent.click(screen.getByLabelText("Sede"));
    await userEvent.click(screen.getByLabelText("Professor"));
    await userEvent.click(screen.getByLabelText("Pedir confirmação de leitura"));
    await userEvent.click(screen.getByRole("button", { name: "Salvar rascunho" }));
    expect(calls[0]).toMatchObject({
      url: "/api/bff/communication/announcements",
      method: "POST",
      body: {
        title: "Reunião",
        body: "Sexta às 14h",
        unit_ids: ["u1"],
        role_codes: ["teacher"],
        class_group_ids: [],
        requires_ack: true,
        send_email: true,
        expires_on: null,
      },
    });
    expect(routerMock.push).toHaveBeenCalledWith("/app/comunicacao/new");
  });

  it("edits a draft and shows field errors", async () => {
    stubFetch(() => problem(422, "validation_error", "Erro", { title: ["Informe o título."] }));
    render(
      <AnnouncementFormDialog
        options={{ ...OPTIONS, units: [OPTIONS.units[0]!], class_groups: [] }}
        initial={DRAFT}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Editar" }));
    expect(screen.getByLabelText("Sede")).toBeChecked();
    expect(screen.getByText("Nenhuma opção disponível.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Salvar" }));
    expect(calls[0]).toMatchObject({
      url: "/api/bff/communication/announcements/a1",
      method: "PUT",
    });
    expect(await screen.findByText("Informe o título.")).toBeInTheDocument();
  });
});

describe("announcement actions", () => {
  it("previews the audience and publishes", async () => {
    stubFetch((url) =>
      url.endsWith("audience-preview") ? jsonResponse({ recipients: 3 }) : jsonResponse(DRAFT),
    );
    render(<AnnouncementActions announcement={DRAFT} />);
    await userEvent.click(screen.getByRole("button", { name: "Publicar" }));
    expect(
      await screen.findByText(/3 destinatário\(s\) vão receber o comunicado e um e-mail/),
    ).toBeInTheDocument();
    expect(calls[0]).toMatchObject({
      url: "/api/bff/communication/audience-preview",
      body: { unit_ids: ["u1"], role_codes: ["teacher"], class_group_ids: [] },
    });
    const dialog = screen.getByRole("alertdialog");
    await userEvent.click(within(dialog).getByRole("button", { name: "Publicar" }));
    expect(calls[1]).toMatchObject({
      url: "/api/bff/communication/announcements/a1/publish",
      method: "POST",
    });
    expect(routerMock.refresh).toHaveBeenCalled();
  });

  it("blocks publishing without recipients", async () => {
    stubFetch(() => jsonResponse({ recipients: 0 }));
    render(<AnnouncementActions announcement={{ ...DRAFT, send_email: false }} />);
    await userEvent.click(screen.getByRole("button", { name: "Publicar" }));
    expect(await screen.findByText(/Nenhum destinatário corresponde/)).toBeInTheDocument();
    expect(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Publicar" }),
    ).toBeDisabled();
  });

  it("shows the error when publishing fails", async () => {
    stubFetch((url) =>
      url.endsWith("audience-preview")
        ? jsonResponse({ recipients: 2 })
        : problem(422, "audience_empty", "Nenhum destinatário corresponde ao público escolhido."),
    );
    render(<AnnouncementActions announcement={{ ...DRAFT, send_email: false }} />);
    await userEvent.click(screen.getByRole("button", { name: "Publicar" }));
    expect(
      await screen.findByText(/2 destinatário\(s\) vão receber o comunicado\./),
    ).toBeInTheDocument();
    await userEvent.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Publicar" }),
    );
    expect(
      await screen.findByText("Nenhum destinatário corresponde ao público escolhido."),
    ).toBeInTheDocument();
  });

  it("archives a published announcement", async () => {
    stubFetch(() => jsonResponse({ ...DRAFT, status: "archived" }));
    render(<AnnouncementActions announcement={{ ...DRAFT, status: "published" }} />);
    expect(screen.queryByRole("button", { name: "Publicar" })).not.toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Arquivar" }));
    expect(screen.getByText(/As confirmações de leitura são mantidas/)).toBeInTheDocument();
    await userEvent.click(
      within(screen.getByRole("alertdialog")).getByRole("button", { name: "Arquivar" }),
    );
    expect(calls[0]).toMatchObject({ url: "/api/bff/communication/announcements/a1/archive" });
  });

  it("renders nothing to do for archived announcements", () => {
    const { container } = render(
      <AnnouncementActions announcement={{ ...DRAFT, status: "archived" }} />,
    );
    expect(container.querySelectorAll("button")).toHaveLength(0);
  });
});

describe("inbox", () => {
  it("acknowledges an announcement that requires it", async () => {
    stubFetch(() => jsonResponse(ITEM));
    render(<InboxItemActions item={ITEM} />);
    await userEvent.click(screen.getByRole("button", { name: "Confirmar leitura" }));
    expect(calls[0]).toMatchObject({
      url: "/api/bff/communication/inbox/a1/acknowledge",
      method: "POST",
    });
  });

  it("marks as read and reports errors", async () => {
    stubFetch(() => problem(404, "announcement_not_found", "Comunicado não encontrado."));
    render(<InboxItemActions item={{ ...ITEM, requires_ack: false }} />);
    await userEvent.click(screen.getByRole("button", { name: "Marcar como lido" }));
    expect(calls[0]).toMatchObject({ url: "/api/bff/communication/inbox/a1/read" });
    expect(await screen.findByText("Comunicado não encontrado.")).toBeInTheDocument();
  });

  it("has no actions once read", () => {
    const { container } = render(
      <InboxItemActions item={{ ...ITEM, requires_ack: false, read_at: "2026-12-20T11:00:00Z" }} />,
    );
    expect(container.querySelectorAll("button")).toHaveLength(0);
  });

  it("toggles notification preferences", async () => {
    stubFetch(() => problem(422, "validation_error", "Canal inválido."));
    render(
      <PreferencesForm
        preferences={[
          { category: "announcement", channel: "email", enabled: true },
          { category: "announcement", channel: "push", enabled: true },
        ]}
      />,
    );
    expect(screen.getByText(/Disponível quando o aplicativo/)).toBeInTheDocument();
    await userEvent.click(screen.getByLabelText(/Comunicados por e-mail/));
    expect(calls[0]).toMatchObject({
      url: "/api/bff/communication/preferences",
      method: "PUT",
      body: { category: "announcement", channel: "email", enabled: false },
    });
    expect(await screen.findByText("Canal inválido.")).toBeInTheDocument();
  });
});

describe("message templates", () => {
  const TEMPLATE: S["MessageTemplate"] = {
    id: "t1",
    code: "announcement.published",
    name: "Comunicado",
    channel: "push",
    subject: "${title}",
    body: "${body}",
    is_active: true,
  };

  it("creates a template", async () => {
    stubFetch(() => jsonResponse(TEMPLATE, 201));
    render(<TemplateFormDialog />);
    await userEvent.click(screen.getByRole("button", { name: "Novo modelo" }));
    await userEvent.type(screen.getByLabelText("Código"), "aviso");
    await userEvent.type(screen.getByLabelText("Nome"), "Aviso");
    await userEvent.type(screen.getByLabelText("Assunto ou título"), "Oi");
    await userEvent.type(screen.getByLabelText("Corpo"), "Texto");
    await userEvent.click(screen.getByRole("button", { name: "Salvar" }));
    expect(calls[0]).toMatchObject({
      url: "/api/bff/communication/templates",
      method: "POST",
      body: {
        code: "aviso",
        name: "Aviso",
        channel: "email",
        subject: "Oi",
        body: "Texto",
        is_active: true,
      },
    });
  });

  it("edits keeping code and channel", async () => {
    stubFetch(() => jsonResponse(TEMPLATE));
    render(<TemplateFormDialog initial={TEMPLATE} />);
    await userEvent.click(screen.getByRole("button", { name: "Editar Comunicado" }));
    expect(screen.getByLabelText("Código")).toHaveAttribute("readonly");
    await userEvent.click(screen.getByLabelText("Modelo ativo"));
    await userEvent.click(screen.getByRole("button", { name: "Salvar" }));
    expect(calls[0]).toMatchObject({
      url: "/api/bff/communication/templates/t1",
      method: "PUT",
      body: { code: "announcement.published", channel: "push", is_active: false },
    });
  });
});
