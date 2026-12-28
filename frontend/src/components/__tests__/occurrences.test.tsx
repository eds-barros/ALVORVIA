import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { OccurrenceActions } from "@/components/pedagogical/occurrence-actions";
import { OccurrenceDialog } from "@/components/pedagogical/occurrence-form";
import { OccurrenceTable } from "@/components/pedagogical/occurrence-table";
import { OccurrenceTypes } from "@/components/pedagogical/occurrence-types";
import { PortalOccurrenceCard } from "@/components/pedagogical/portal-occurrences";
import { buildDashboard } from "@/lib/dashboard";
import {
  measureText,
  occurrenceStatus,
  type OccurrenceDetail,
  type OccurrenceType,
  type PortalOccurrence,
} from "@/lib/occurrences";
import { axeViolations, formatViolations } from "@/test/axe";
import { jsonResponse } from "@/test/jwt";

const calls: { url: string; method: string; body: Record<string, unknown> | null }[] = [];
let respond: (url: string) => Response;
beforeEach(() => {
  calls.length = 0;
  respond = () => jsonResponse({});
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string, init?: RequestInit) => {
      const body = init?.body ? JSON.parse(String(init.body)) : null;
      calls.push({ url, method: init?.method ?? "GET", body });
      return respond(url);
    }),
  );
});
afterEach(() => vi.unstubAllGlobals());

async function expectAccessible(node: Element) {
  expect(formatViolations(await axeViolations(node))).toBe("");
}

const types: OccurrenceType[] = [
  { id: "t1", name: "Conflito", severity: "medium", is_active: true },
  { id: "t2", name: "Antigo", severity: "light", is_active: false },
];
const detail = (over: Partial<OccurrenceDetail> = {}): OccurrenceDetail => ({
  id: "o1",
  student_id: "s1",
  student_name: "Lia Souza",
  registration_number: "2027001",
  unit_name: "Sede",
  class_group_name: "1º A",
  type_id: "t1",
  type_name: "Conflito",
  severity: "medium",
  occurred_on: "2027-03-10",
  status: "open",
  measure: "",
  requires_acknowledgement: true,
  acknowledged: false,
  is_late: false,
  published_at: null,
  recorded_by_name: "Ana Lima",
  occurred_at_time: "09:40",
  description: "Discussão na fila do recreio.",
  suspension_start: null,
  suspension_end: null,
  family_message: "",
  closed_reason: "",
  decided_by_name: "",
  cancelled_by_name: "",
  created_at: "2027-03-10T13:00:00Z",
  acknowledgements: [],
  can_edit: true,
  can_manage: true,
  ...over,
});
const portal = (over: Partial<PortalOccurrence> = {}): PortalOccurrence => ({
  id: "o1",
  occurred_on: "2027-03-10",
  type_name: "Conflito",
  status: "published",
  measure: "suspension",
  suspension_start: "2027-03-11",
  suspension_end: "2027-03-12",
  family_message: "Conversamos com Lia sobre o recreio.",
  published_at: "2027-03-10T15:00:00Z",
  requires_acknowledgement: true,
  acknowledged_at: null,
  can_acknowledge: true,
  ...over,
});

describe("registro", () => {
  it("busca o aluno, exige a escolha e envia o relato", async () => {
    const user = userEvent.setup();
    respond = (url) =>
      url.includes("students")
        ? jsonResponse([
            { id: "s1", name: "Lia Souza", registration_number: "1", class_group_name: "1º A" },
            { id: "s2", name: "Lia Prado", registration_number: "2", class_group_name: "" },
          ])
        : jsonResponse({});
    render(<OccurrenceDialog types={types} today="2027-03-10" />);
    await user.click(screen.getByRole("button", { name: "Registrar ocorrência" }));
    const dialog = within(screen.getByRole("dialog"));
    expect(dialog.queryByRole("option", { name: /Antigo/ })).toBeNull();
    await user.click(dialog.getByRole("button", { name: "Salvar" }));
    expect(dialog.getAllByText("Busque e escolha o aluno.").length).toBeGreaterThan(0);
    expect(calls).toHaveLength(0);

    await user.type(dialog.getByRole("textbox", { name: "Aluno" }), "lia{Enter}");
    expect(calls[0]!.url).toBe("/api/bff/pedagogical/students?q=lia");
    await user.click(await dialog.findByRole("radio", { name: /Lia Souza/ }));
    await user.selectOptions(dialog.getByLabelText("Tipo"), "t1");
    await user.type(dialog.getByLabelText("O que aconteceu"), "Discussão na fila.");
    await expectAccessible(screen.getByRole("dialog"));
    await user.click(dialog.getByRole("button", { name: "Salvar" }));
    expect(calls[1]).toMatchObject({
      url: "/api/bff/pedagogical/occurrences",
      method: "POST",
      body: {
        student_id: "s1",
        type_id: "t1",
        occurred_on: "2027-03-10",
        occurred_at_time: null,
        description: "Discussão na fila.",
      },
    });
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("escolhe sozinho o único aluno e avisa quando não acha", async () => {
    const user = userEvent.setup();
    respond = () => jsonResponse([]);
    render(<OccurrenceDialog types={[]} today="2027-03-10" />);
    await user.click(screen.getByRole("button", { name: "Registrar ocorrência" }));
    expect(screen.getByText("Nenhum tipo de ocorrência cadastrado")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Buscar" }));
    expect(await screen.findByText(/Nenhum aluno encontrado/)).toBeInTheDocument();
    respond = () =>
      jsonResponse([{ id: "s1", name: "Lia", registration_number: "1", class_group_name: "" }]);
    await user.click(screen.getByRole("button", { name: "Buscar" }));
    expect(await screen.findByRole("radio", { name: /Lia/ })).toBeChecked();
  });

  it("corrige o relato mantendo o tipo desativado", async () => {
    const user = userEvent.setup();
    render(<OccurrenceDialog types={types} today="2027-03-12" item={detail({ type_id: "t2" })} />);
    await user.click(screen.getByRole("button", { name: "Corrigir relato" }));
    expect(screen.getByLabelText("Tipo")).toHaveValue("t2");
    await user.click(screen.getByRole("button", { name: "Salvar" }));
    expect(calls[0]).toMatchObject({
      url: "/api/bff/pedagogical/occurrences/o1",
      method: "PUT",
      body: { type_id: "t2", occurred_at_time: "09:40" },
    });
  });
});

describe("análise", () => {
  it("comunica com suspensão e mostra o erro no campo", async () => {
    const user = userEvent.setup();
    const message = "Informe o último dia.";
    respond = () =>
      jsonResponse(
        {
          type: "about:blank",
          title: "x",
          status: 422,
          code: "validation_error",
          detail: message,
          errors: { suspension_end: [message] },
        },
        422,
      );
    render(<OccurrenceActions item={detail()} />);
    await user.click(screen.getByRole("button", { name: "Comunicar a família" }));
    expect(screen.queryByLabelText("Primeiro dia")).toBeNull();
    await user.selectOptions(screen.getByLabelText("Medida"), "suspension");
    await user.type(screen.getByLabelText("Primeiro dia"), "2027-03-11");
    await user.type(screen.getByLabelText("Texto para a família"), "Conversamos com Lia.");
    await user.click(screen.getByRole("button", { name: "Comunicar" }));
    expect(calls[0]).toMatchObject({
      url: "/api/bff/pedagogical/occurrences/o1/publish",
      body: {
        measure: "suspension",
        family_message: "Conversamos com Lia.",
        requires_acknowledgement: true,
        suspension_start: "2027-03-11",
        suspension_end: null,
      },
    });
    expect(await screen.findByLabelText("Último dia")).toHaveAccessibleDescription(message);
    await expectAccessible(screen.getByRole("dialog"));
  });

  it("arquiva, registra a ciência presencial e cancela", async () => {
    const user = userEvent.setup();
    const { rerender } = render(<OccurrenceActions item={detail()} />);
    await user.click(screen.getByRole("button", { name: "Arquivar" }));
    await user.type(screen.getByLabelText("Motivo"), "Relato repetido.");
    await user.click(screen.getByRole("button", { name: "Arquivar" }));
    rerender(<OccurrenceActions item={detail({ status: "published" })} />);
    await user.click(screen.getByRole("button", { name: "Ciência presencial" }));
    await user.type(screen.getByLabelText("Quem tomou ciência"), "Rita Souza");
    await user.type(screen.getByLabelText("Como foi"), "Assinou a ficha.");
    await user.click(screen.getByRole("button", { name: "Registrar ciência" }));
    await user.click(screen.getByRole("button", { name: "Cancelar ocorrência" }));
    await user.type(screen.getByLabelText("Motivo"), "Aluno errado.");
    await user.click(screen.getByRole("button", { name: "Cancelar ocorrência" }));
    expect(calls.map((c) => [c.url.split("/o1/")[1], c.body])).toEqual([
      ["dismiss", { reason: "Relato repetido." }],
      ["acknowledgement", { person_name: "Rita Souza", note: "Assinou a ficha." }],
      ["cancel", { reason: "Aluno errado." }],
    ]);
  });

  it("não oferece passos a quem só registra nem depois de encerrada", () => {
    const { container, rerender } = render(
      <OccurrenceActions item={detail({ can_manage: false })} />,
    );
    expect(container).toBeEmptyDOMElement();
    rerender(<OccurrenceActions item={detail({ status: "cancelled" })} />);
    expect(container).toBeEmptyDOMElement();
    rerender(
      <OccurrenceActions item={detail({ status: "published", requires_acknowledgement: false })} />,
    );
    expect(screen.getAllByRole("button")).toHaveLength(1);
  });
});

describe("tipos e lista", () => {
  it("cria e desativa tipos", async () => {
    const user = userEvent.setup();
    const { container, rerender } = render(<OccurrenceTypes items={[]} />);
    expect(screen.getByText("Nenhum tipo")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Novo tipo" }));
    await user.type(screen.getByLabelText("Nome"), "Atraso");
    await user.click(screen.getByRole("button", { name: "Salvar" }));
    rerender(<OccurrenceTypes items={types} />);
    await expectAccessible(container);
    await user.click(screen.getByRole("button", { name: "Editar Conflito" }));
    await user.click(screen.getByLabelText("Disponível para novos registros"));
    await user.click(screen.getByRole("button", { name: "Salvar" }));
    expect(calls.map((c) => [c.method, c.body])).toEqual([
      ["POST", { name: "Atraso", severity: "light", is_active: true }],
      ["PUT", { name: "Conflito", severity: "medium", is_active: false }],
    ]);
  });

  it("leva ao detalhe na área de quem lê", async () => {
    const { container } = render(
      <OccurrenceTable items={[detail()]} base="/app/professor/ocorrencias" />,
    );
    expect(screen.getByRole("link", { name: "Lia Souza" })).toHaveAttribute(
      "href",
      "/app/professor/ocorrencias/o1",
    );
    expect(screen.getByText("Em análise")).toBeInTheDocument();
    await expectAccessible(container);
  });

  it("resume a situação e a medida", () => {
    const label = (over: Partial<OccurrenceDetail>) => occurrenceStatus(detail(over)).label;
    expect(label({ status: "dismissed" })).toBe("Arquivada");
    expect(label({ status: "cancelled" })).toBe("Cancelada");
    expect(label({ status: "published" })).toBe("Aguardando ciência");
    expect(label({ status: "published", is_late: true })).toBe("Ciência atrasada");
    expect(label({ status: "published", acknowledged: true })).toBe("Família ciente");
    expect(label({ status: "published", requires_acknowledgement: false })).toBe("Comunicada");
    expect(measureText(detail())).toBe("Nenhuma");
    expect(measureText(portal({ measure: "meeting" }))).toBe("Convocação para reunião");
    expect(measureText(portal())).toBe("Suspensão de 11/03/2027 a 12/03/2027");
    expect(measureText(portal({ suspension_end: "2027-03-11" }))).toBe("Suspensão em 11/03/2027");
  });

  it("leva as pendências ao painel de início", () => {
    const keys = (occurrences: { open: number; awaiting: number; late: number }) =>
      buildDashboard({ today: "2027-03-10", occurrences }).actions.map((a) => a.title);
    expect(keys({ open: 2, awaiting: 3, late: 1 })).toEqual([
      "2 ocorrências em análise",
      "1 ocorrência sem ciência no prazo",
    ]);
    expect(keys({ open: 0, awaiting: 3, late: 0 })).toEqual([]);
  });
});

describe("portal", () => {
  it("dá ciência e mostra o erro da API", async () => {
    const user = userEvent.setup();
    respond = () =>
      jsonResponse(
        { type: "about:blank", title: "x", status: 409, code: "c", detail: "A situação mudou." },
        409,
      );
    const { container } = render(<PortalOccurrenceCard item={portal()} />);
    await expectAccessible(container);
    await user.click(screen.getByRole("button", { name: /Estou ciente/ }));
    expect(calls[0]).toMatchObject({
      url: "/api/bff/pedagogical/portal/occurrences/o1/acknowledge",
      method: "POST",
    });
    expect(await screen.findByRole("alert")).toHaveTextContent("A situação mudou.");
  });

  it("mostra a ciência dada e a cancelada sem botão", () => {
    const { rerender } = render(
      <PortalOccurrenceCard
        item={portal({ can_acknowledge: false, acknowledged_at: "2027-03-11T12:00:00Z" })}
      />,
    );
    expect(screen.getByText(/Você deu ciência em/)).toBeInTheDocument();
    rerender(
      <PortalOccurrenceCard
        item={portal({ status: "cancelled", measure: "none", can_acknowledge: false })}
      />,
    );
    expect(screen.getByText("Cancelada")).toBeInTheDocument();
    expect(screen.queryByText("Medida:")).toBeNull();
    expect(screen.queryByRole("button")).toBeNull();
  });
});
