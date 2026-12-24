import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { MovementDialog, MovementHistory } from "@/components/enrollment/movements";
import type { components } from "@/lib/api/schema";
import { movementKind, movementRoute, movementStatus } from "@/lib/enrollment";
import { todayIso } from "@/lib/format";
import { axeViolations, formatViolations } from "@/test/axe";
import { jsonResponse } from "@/test/jwt";

const calls: { url: string; method: string; body: string }[] = [];
function stub(handler: (url: string, method: string) => Response) {
  calls.length = 0;
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      calls.push({ url, method: init?.method ?? "GET", body: String(init?.body ?? "") });
      return handler(url, init?.method ?? "GET");
    }),
  );
}

const option = (id: string, name: string, available: number) => ({
  id,
  name,
  shift_label: "Tarde",
  unit_name: "Sede",
  period_name: "2027",
  capacity: 2,
  taken: 2 - available,
  available,
});
const MOVEMENT: components["schemas"]["Movement"] = {
  id: "m1",
  enrollment_id: "e1",
  student_name: "Lia Souza",
  registration_number: "1",
  kind: "external_transfer",
  status: "applied",
  effective_date: "2027-06-30",
  reason: "Mudança de cidade",
  unit_name: "Sede",
  class_group_name: "1º A",
  to_unit_name: "",
  to_class_group_name: "",
  destination_school: "Escola Horizonte",
  created_at: "2027-06-30T12:00:00Z",
  has_statement: true,
};
const ALL = ["internal_transfer", "lock", "cancel", "external_transfer"];

function dialog(props: Partial<React.ComponentProps<typeof MovementDialog>> = {}) {
  return render(
    <MovementDialog enrollmentId="e1" allowed={ALL} others={[]} canOverride={false} {...props} />,
  );
}
const openDialog = () =>
  userEvent.click(screen.getByRole("button", { name: "Registrar movimentação" }));

beforeEach(() => {
  stub((url) =>
    url.includes("transfer-options")
      ? jsonResponse([option("g2", "1º B", 1), option("g3", "1º C", 0)])
      : jsonResponse({ id: "m1" }, 201),
  );
});
afterEach(() => vi.unstubAllGlobals());

describe("MovementDialog", () => {
  it("mostra só os tipos permitidos e o efeito do escolhido", async () => {
    dialog({ allowed: ["return", "cancel"], others: ["Ano letivo 2028"] });
    await openDialog();
    const kind = screen.getByLabelText("Tipo");
    expect([...kind.querySelectorAll("option")].map((o) => o.textContent)).toEqual([
      "Selecione",
      "Reingresso",
      "Cancelamento",
    ]);
    await userEvent.selectOptions(kind, "cancel");
    expect(screen.getByText(/A matrícula é encerrada e a vaga é liberada/)).toBeInTheDocument();
    expect(screen.getByText(/também tem matrícula em Ano letivo 2028/)).toBeInTheDocument();
    const violations = await axeViolations(document.body);
    expect(violations, formatViolations(violations)).toEqual([]);
  });

  it("transfere para uma turma com vaga", async () => {
    dialog();
    await openDialog();
    await userEvent.selectOptions(screen.getByLabelText("Tipo"), "internal_transfer");
    await screen.findByRole("option", { name: /1º B · Tarde · Sede · 1 vaga/ });
    await userEvent.selectOptions(screen.getByLabelText("Turma de destino"), "g2");
    await userEvent.type(screen.getByLabelText("Motivo"), "Troca de turno");
    await userEvent.click(screen.getByRole("button", { name: "Registrar" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    const post = calls.find((c) => c.method === "POST")!;
    expect(post.url).toContain("enrollment/enrollments/e1/movements");
    expect(JSON.parse(post.body)).toMatchObject({
      kind: "internal_transfer",
      class_group_id: "g2",
      effective_date: todayIso(),
      reason: "Troca de turno",
    });
  });

  it("turma lotada bloqueia sem permissão e pede justificativa com permissão", async () => {
    const { unmount } = dialog();
    await openDialog();
    await userEvent.selectOptions(screen.getByLabelText("Tipo"), "internal_transfer");
    await screen.findByRole("option", { name: /1º C.*lotada/ });
    await userEvent.selectOptions(screen.getByLabelText("Turma de destino"), "g3");
    expect(screen.getByText("Turma lotada")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Registrar" })).toBeDisabled();
    unmount();
    dialog({ canOverride: true });
    await openDialog();
    await userEvent.selectOptions(screen.getByLabelText("Tipo"), "internal_transfer");
    await screen.findByRole("option", { name: /1º C.*lotada/ });
    await userEvent.selectOptions(screen.getByLabelText("Turma de destino"), "g3");
    expect(screen.getByLabelText("Justificativa da vaga excedente")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Registrar" })).toBeEnabled();
  });

  it("data futura agenda a saída, e não vale para transferência interna", async () => {
    dialog();
    await openDialog();
    await userEvent.selectOptions(screen.getByLabelText("Tipo"), "external_transfer");
    const date = screen.getByLabelText("Data de efetivação");
    await userEvent.clear(date);
    await userEvent.type(date, "2099-01-10");
    expect(screen.getByRole("button", { name: "Agendar" })).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText("Tipo"), "internal_transfer");
    expect(date).toHaveValue(todayIso());
  });

  it("mostra o erro da API no campo", async () => {
    stub(() =>
      jsonResponse(
        {
          title: "Erro",
          status: 422,
          code: "x",
          detail: "Revise os dados.",
          errors: { reason: ["Informe o motivo."] },
        },
        422,
      ),
    );
    dialog();
    await openDialog();
    await userEvent.selectOptions(screen.getByLabelText("Tipo"), "lock");
    await userEvent.click(screen.getByRole("button", { name: "Registrar" }));
    expect(await screen.findByText("Informe o motivo.")).toBeInTheDocument();
  });

  it("avisa quando não há turma de destino ou a busca falha", async () => {
    stub(() => jsonResponse([]));
    const { unmount } = dialog();
    await openDialog();
    await userEvent.selectOptions(screen.getByLabelText("Tipo"), "internal_transfer");
    expect(await screen.findByText("Nenhuma turma de destino")).toBeInTheDocument();
    unmount();
    stub(() =>
      jsonResponse({ title: "Erro", status: 500, code: "x", detail: "Falhou.", errors: {} }, 500),
    );
    dialog();
    await openDialog();
    await userEvent.selectOptions(screen.getByLabelText("Tipo"), "internal_transfer");
    expect(await screen.findByText("Falhou.")).toBeInTheDocument();
  });
});

describe("MovementHistory", () => {
  it("abre a declaração e desfaz o agendamento", async () => {
    const open = vi.fn();
    vi.stubGlobal("open", open);
    stub((url) =>
      jsonResponse(
        url.includes("statement")
          ? { url: "https://files.test/d.pdf", expires_in: 60, filename: "d.pdf" }
          : MOVEMENT,
      ),
    );
    render(
      <MovementHistory
        canManage
        items={[
          MOVEMENT,
          { ...MOVEMENT, id: "m2", kind: "cancel", status: "scheduled", has_statement: false },
        ]}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Declaração" }));
    await waitFor(() => expect(open).toHaveBeenCalled());
    await userEvent.click(screen.getByRole("button", { name: "Desfazer agendamento" }));
    await waitFor(() => expect(calls.at(-1)?.url).toContain("movements/m2/withdraw"));
    const violations = await axeViolations(document.body);
    expect(violations, formatViolations(violations)).toEqual([]);
  });

  it("mostra falha e esconde as ações de quem só consulta", async () => {
    stub(() =>
      jsonResponse(
        { title: "Erro", status: 409, code: "x", detail: "Indisponível.", errors: {} },
        409,
      ),
    );
    const { rerender } = render(<MovementHistory canManage items={[MOVEMENT]} />);
    await userEvent.click(screen.getByRole("button", { name: "Declaração" }));
    expect(await screen.findByText("Indisponível.")).toBeInTheDocument();
    rerender(<MovementHistory canManage={false} items={[MOVEMENT]} />);
    expect(screen.queryByRole("button")).toBeNull();
  });
});

it("rótulos e rota da movimentação", () => {
  expect(movementKind("lock")).toBe("Trancamento");
  expect(movementKind("x")).toBe("x");
  expect(movementStatus("x").label).toBe("x");
  expect(movementRoute(MOVEMENT)).toBe("1º A → Escola Horizonte");
  const internal = { ...MOVEMENT, destination_school: "", to_class_group_name: "1º B" };
  expect(movementRoute({ ...internal, to_unit_name: "Sede" })).toBe("1º A → 1º B");
  expect(movementRoute({ ...internal, to_unit_name: "Norte" })).toBe("1º A (Sede) → 1º B (Norte)");
  expect(movementRoute({ ...MOVEMENT, destination_school: "" })).toBe("1º A");
});
