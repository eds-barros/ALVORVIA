import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { GlobalSearch } from "@/components/layout/global-search";
import { InboxBell } from "@/components/layout/inbox-bell";
import { BACKOFFICE_NAV } from "@/lib/navigation";
import { axeViolations, formatViolations } from "@/test/axe";

const FOUND = {
  students: [
    {
      person_id: "p1",
      name: "Lia Souza",
      registration_number: "2026001",
      class_group_name: "1º A",
      unit_name: "Sede",
    },
  ],
  people: [{ person_id: "p2", name: "Rita Souza", roles: ["guardian"] }],
  class_groups: [{ id: "g1", name: "1º A", period_name: "2026", unit_name: "Sede" }],
};
const NOTHING = { students: [], people: [], class_groups: [] };
const fetchMock = vi.fn();
const reply = (body: unknown, status = 200) =>
  fetchMock.mockImplementation(async () => new Response(JSON.stringify(body), { status }));

beforeEach(() => {
  fetchMock.mockReset();
  reply(FOUND);
  vi.stubGlobal("fetch", fetchMock);
});
afterEach(() => vi.unstubAllGlobals());

function openSearch() {
  render(<GlobalSearch pages={BACKOFFICE_NAV} />);
  fireEvent.keyDown(window, { key: "k", ctrlKey: true });
  return screen.getByRole("searchbox");
}

describe("GlobalSearch", () => {
  it("abre com Ctrl+K, agrupa os resultados e anda com as setas", async () => {
    const user = userEvent.setup();
    const input = openSearch();
    await user.type(input, "s");
    expect(screen.getByRole("status")).toHaveTextContent("Digite ao menos 2 letras");
    await user.type(input, "ouza");
    const student = await screen.findByRole("link", { name: /Lia Souza/ });
    expect(student).toHaveAttribute("href", "/app/pessoas/p1");
    expect(student).toHaveTextContent("1º A, RA 2026001, Sede");
    expect(screen.getByRole("link", { name: /Rita Souza/ })).toHaveTextContent("Responsável");
    expect(screen.getByRole("status")).toHaveTextContent("3 resultados");
    // Só a última digitação vai ao servidor, e o termo não aparece na URL.
    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect([url, init.method, init.body]).toEqual([
      "/api/bff/people/search",
      "POST",
      JSON.stringify({ q: "souza" }),
    ]);
    await user.keyboard("{ArrowDown}");
    expect(student).toHaveFocus();
    await user.keyboard("{ArrowUp}");
    expect(input).toHaveFocus();
    const violations = await axeViolations(document.body);
    expect(violations, formatViolations(violations)).toEqual([]);
    fireEvent.click(student);
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
  });

  it("acha páginas do menu sem acento", async () => {
    reply(NOTHING);
    const user = userEvent.setup();
    await user.type(openSearch(), "calendario");
    expect(await screen.findByRole("link", { name: /Calendário/ })).toHaveAttribute(
      "href",
      "/app/calendario",
    );
  });

  it("avisa quando nada é encontrado e quando a busca falha", async () => {
    reply(NOTHING);
    const user = userEvent.setup();
    render(<GlobalSearch pages={[]} />);
    await user.click(screen.getByRole("button", { name: "Buscar aluno, turma ou página" }));
    const input = screen.getByRole("searchbox");
    await user.type(input, "xyz");
    expect(await screen.findByText(/Nada encontrado/)).toBeInTheDocument();
    reply({}, 500);
    await user.type(input, "w");
    expect(await screen.findByText(/Não foi possível concluir/)).toBeInTheDocument();
  });
});

describe("InboxBell", () => {
  it("diz quantos comunicados faltam ler", () => {
    const { rerender } = render(<InboxBell unread={12} />);
    expect(screen.getByRole("link", { name: "Meus comunicados: 12 não lidos" })).toHaveTextContent(
      "9+",
    );
    rerender(<InboxBell unread={0} />);
    expect(screen.getByRole("link", { name: "Meus comunicados" })).toHaveTextContent("");
  });
});
