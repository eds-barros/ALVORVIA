import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { PushToggle } from "@/components/portal/push-toggle";
import { OfflineBanner, ServiceWorkerRegistrar } from "@/components/portal/pwa";
import { InstitutionSwitcher, StudentSwitcher } from "@/components/portal/switchers";
import { inboxStatus } from "@/lib/communication";
import { isPortalOnly } from "@/lib/navigation";
import {
  institutionUrl,
  relationshipLabel,
  selectedStudent,
  STUDENT_COOKIE,
  vapidKeyBytes,
  type PortalStudent,
} from "@/lib/portal";
import { axeViolations, formatViolations } from "@/test/axe";
import { jsonResponse } from "@/test/jwt";
import { routerMock } from "@/test/mocks/next-navigation";

const JOAO: PortalStudent = {
  id: "s1",
  name: "João Silva",
  registration_number: "2026001",
  unit_name: "Sede",
  status: "active",
  relationship: "mother",
  is_financial: true,
  is_payer: true,
};
const ANA: PortalStudent = { ...JOAO, id: "s2", name: "Ana Silva", is_financial: false };

const calls: { url: string; method: string; body: unknown }[] = [];

function stubFetch(handler: (url: string, method: string) => Response) {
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

beforeEach(() => {
  vi.spyOn(routerMock, "refresh");
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("portal helpers", () => {
  it("picks the student from the cookie only while linked", () => {
    expect(selectedStudent([JOAO, ANA], "s2")).toBe(ANA);
    expect(selectedStudent([JOAO, ANA], "outro")).toBe(JOAO);
    expect(selectedStudent([], undefined)).toBeNull();
  });

  it("labels relationships, institution URLs and VAPID keys", () => {
    expect(relationshipLabel("self")).toBe("Você");
    expect(relationshipLabel("x")).toBe("Responsável");
    expect(institutionUrl("b.alvorvia.com.br", new URL("http://a.localhost:3010/portal"))).toBe(
      "http://b.alvorvia.com.br:3010/portal",
    );
    expect(institutionUrl("b.alvorvia.com.br", null)).toBe("https://b.alvorvia.com.br/portal");
    expect(Array.from(vapidKeyBytes("AQID_-8"))).toEqual([1, 2, 3, 255, 239]);
  });

  it("detects portal-only users and inbox states", () => {
    expect(isPortalOnly(["guardian"])).toBe(true);
    expect(isPortalOnly(["guardian", "teacher"])).toBe(false);
    expect(isPortalOnly([])).toBe(false);
    const base = { requires_ack: true, read_at: null, acknowledged_at: null };
    expect(inboxStatus(base).label).toBe("Confirmação pendente");
    expect(inboxStatus({ ...base, requires_ack: false }).label).toBe("Não lido");
    expect(inboxStatus({ ...base, read_at: "x", acknowledged_at: "x" }).label).toBe("Confirmado");
    expect(inboxStatus({ ...base, requires_ack: false, read_at: "x" }).label).toBe("Lido");
  });
});

describe("switchers", () => {
  it("switches the student through a cookie and refreshes", async () => {
    const written: string[] = [];
    vi.spyOn(document, "cookie", "set").mockImplementation((value: string) => {
      written.push(value);
    });
    const { container } = render(<StudentSwitcher students={[JOAO, ANA]} selectedId="s1" />);
    expect(formatViolations(await axeViolations(container))).toBe("");
    await userEvent.selectOptions(screen.getByLabelText("Aluno"), "s2");
    expect(written[0]).toMatch(new RegExp(`^${STUDENT_COOKIE}=s2; Path=/portal;`));
    expect(routerMock.refresh).toHaveBeenCalled();
    expect(screen.getByRole("option", { name: "João Silva (Mãe)" })).toBeInTheDocument();
  });

  it("shows a single student or the empty message", () => {
    const { rerender } = render(<StudentSwitcher students={[JOAO]} selectedId={null} />);
    expect(screen.getByText("João Silva")).toBeInTheDocument();
    expect(screen.queryByLabelText("Aluno")).not.toBeInTheDocument();
    rerender(<StudentSwitcher students={[]} selectedId={null} />);
    expect(screen.getByText("Nenhum aluno vinculado a esta conta.")).toBeInTheDocument();
  });

  it("goes to another institution's portal", async () => {
    const assign = vi.fn();
    vi.stubGlobal("location", {
      ...window.location,
      href: "http://a.localhost:3010/portal",
      assign,
    });
    const institutions = [
      { name: "Escola A", domain: "a.localhost", current: true },
      { name: "Escola B", domain: "b.localhost", current: false },
    ];
    const { rerender } = render(<InstitutionSwitcher institutions={institutions} />);
    await userEvent.selectOptions(screen.getByLabelText("Instituição"), "b.localhost");
    expect(assign).toHaveBeenCalledWith("http://b.localhost:3010/portal");
    rerender(<InstitutionSwitcher institutions={[institutions[0]!]} />);
    expect(screen.queryByLabelText("Instituição")).not.toBeInTheDocument();
  });
});

describe("pwa", () => {
  it("registers the service worker", () => {
    const register = vi.fn().mockResolvedValue({});
    vi.stubGlobal("navigator", { ...navigator, serviceWorker: { register } });
    render(<ServiceWorkerRegistrar />);
    expect(register).toHaveBeenCalledWith("/sw.js", { scope: "/" });
  });

  it("shows the offline banner while disconnected", () => {
    const online = vi.spyOn(navigator, "onLine", "get").mockReturnValue(true);
    render(<OfflineBanner />);
    expect(screen.queryByRole("status")).not.toBeInTheDocument();
    online.mockReturnValue(false);
    act(() => {
      window.dispatchEvent(new Event("offline"));
    });
    expect(screen.getByRole("status")).toHaveTextContent("Sem conexão");
  });
});

function pushEnvironment(existing: boolean, permission: NotificationPermission = "default") {
  const subscription = {
    endpoint: "https://fcm.googleapis.com/fcm/send/abc",
    toJSON: () => ({
      endpoint: "https://fcm.googleapis.com/fcm/send/abc",
      keys: { p256dh: "p", auth: "a" },
    }),
    unsubscribe: vi.fn().mockResolvedValue(true),
  };
  const pushManager = {
    getSubscription: vi.fn().mockResolvedValue(existing ? subscription : null),
    subscribe: vi.fn().mockResolvedValue(subscription),
  };
  vi.stubGlobal("navigator", {
    ...navigator,
    serviceWorker: { ready: Promise.resolve({ pushManager }), register: vi.fn() },
  });
  vi.stubGlobal("PushManager", function PushManager() {});
  const requestPermission = vi.fn().mockResolvedValue("granted");
  vi.stubGlobal("Notification", { permission, requestPermission });
  return { subscription, pushManager, requestPermission };
}

describe("push toggle", () => {
  it("explains when the browser has no push", async () => {
    vi.stubGlobal("navigator", { ...navigator, serviceWorker: undefined });
    const { container } = render(<PushToggle />);
    await waitFor(() => expect(container).toHaveTextContent("Este navegador não recebe"));
  });

  it("explains when the institution has no push keys", async () => {
    pushEnvironment(false);
    stubFetch(() => jsonResponse({ enabled: false, public_key: "" }));
    render(<PushToggle />);
    expect(await screen.findByText(/ainda não estão disponíveis/)).toBeInTheDocument();
  });

  it("explains when notifications are blocked", async () => {
    pushEnvironment(false, "denied");
    stubFetch(() => jsonResponse({ enabled: true, public_key: "AQID" }));
    render(<PushToggle />);
    expect(await screen.findByText(/foram bloqueadas/)).toBeInTheDocument();
  });

  it("subscribes this device", async () => {
    const env = pushEnvironment(false);
    stubFetch((url) =>
      url.endsWith("config")
        ? jsonResponse({ enabled: true, public_key: "AQID" })
        : new Response(null, { status: 204 }),
    );
    render(<PushToggle />);
    await userEvent.click(await screen.findByRole("button", { name: /Ativar notificações/ }));
    expect(env.requestPermission).toHaveBeenCalled();
    expect(env.pushManager.subscribe).toHaveBeenCalledWith(
      expect.objectContaining({ userVisibleOnly: true }),
    );
    expect(calls[1]).toMatchObject({
      url: "/api/bff/communication/push/subscriptions",
      method: "POST",
      body: { endpoint: "https://fcm.googleapis.com/fcm/send/abc" },
    });
    expect(
      await screen.findByRole("button", { name: /Desativar notificações/ }),
    ).toBeInTheDocument();
  });

  it("rolls back when the server refuses the subscription", async () => {
    const env = pushEnvironment(false);
    stubFetch((url) =>
      url.endsWith("config")
        ? jsonResponse({ enabled: true, public_key: "AQID" })
        : jsonResponse(
            {
              type: "about:blank",
              title: "Erro",
              status: 422,
              code: "x",
              detail: "Serviço de push não suportado.",
              errors: {},
            },
            422,
          ),
    );
    render(<PushToggle />);
    await userEvent.click(await screen.findByRole("button", { name: /Ativar notificações/ }));
    expect(await screen.findByText("Serviço de push não suportado.")).toBeInTheDocument();
    expect(env.subscription.unsubscribe).toHaveBeenCalled();
  });

  it("keeps it off when permission is dismissed", async () => {
    const env = pushEnvironment(false);
    env.requestPermission.mockResolvedValue("default");
    stubFetch(() => jsonResponse({ enabled: true, public_key: "AQID" }));
    render(<PushToggle />);
    await userEvent.click(await screen.findByRole("button", { name: /Ativar notificações/ }));
    expect(env.pushManager.subscribe).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: /Ativar notificações/ })).toBeInTheDocument();
  });

  it("unsubscribes this device", async () => {
    const env = pushEnvironment(true, "granted");
    stubFetch((url) =>
      url.endsWith("config")
        ? jsonResponse({ enabled: true, public_key: "AQID" })
        : new Response(null, { status: 204 }),
    );
    render(<PushToggle />);
    await userEvent.click(await screen.findByRole("button", { name: /Desativar notificações/ }));
    expect(calls[1]).toMatchObject({
      method: "DELETE",
      body: { endpoint: env.subscription.endpoint },
    });
    expect(env.subscription.unsubscribe).toHaveBeenCalled();
    expect(await screen.findByRole("button", { name: /Ativar notificações/ })).toBeInTheDocument();
  });
});
