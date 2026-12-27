import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { BrandMenu } from "@/components/theme/brand-menu";

vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh: vi.fn() }) }));

const fetchMock = vi.fn();
const primary = () => document.documentElement.style.getPropertyValue("--brand-primary");

beforeEach(() => {
  fetchMock.mockReset().mockImplementation(async () => new Response("{}", { status: 200 }));
  vi.stubGlobal("fetch", fetchMock);
});
afterEach(() => {
  vi.unstubAllGlobals();
  document.documentElement.removeAttribute("style");
});

async function openMenu(current: string | null = null) {
  const user = userEvent.setup();
  render(<BrandMenu current={current} />);
  await user.click(screen.getByRole("button", { name: "Cor e logotipo" }));
  return user;
}

describe("BrandMenu", () => {
  it("mostra a prévia da cor pronta e grava para a escola", async () => {
    const user = await openMenu();
    expect(screen.getByRole("button", { name: "Verde-lousa" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
    await user.click(screen.getByRole("button", { name: "Vinho" }));
    expect(primary()).toBe("#7a2438");
    await user.click(screen.getByRole("button", { name: "Salvar cor" }));
    await waitFor(() => expect(screen.queryByText("Outra cor")).not.toBeInTheDocument());
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("/api/bff/institution/parameters/appearance.brand_color");
    expect(init.method).toBe("PUT");
    expect(JSON.parse(init.body as string)).toEqual({ value: "#7a2438" });
    expect(primary()).toBe("#7a2438");
  });

  it("cancelar desfaz a prévia sem gravar", async () => {
    const user = await openMenu("#1b4f9c");
    await user.click(screen.getByRole("button", { name: "Mostarda" }));
    expect(primary()).toBe("#e0a526");
    await user.click(screen.getByRole("button", { name: "Cancelar" }));
    expect(primary()).toBe("#1b4f9c");
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("aceita qualquer cor e ajusta a que deixaria o texto ilegível", async () => {
    const user = await openMenu();
    const hex = screen.getByLabelText("Outra cor");
    fireEvent.change(hex, { target: { value: "#12" } });
    expect(screen.getByRole("button", { name: "Salvar cor" })).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Escolher na paleta"), {
      target: { value: "#808080" },
    });
    expect(screen.getByText(/usaremos o tom/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Salvar cor" }));
    const init = fetchMock.mock.calls[0]?.[1] as RequestInit;
    expect(JSON.parse(init.body as string)).toEqual({ value: primary() });
    expect(primary()).not.toBe("#808080");
  });

  it("envia o logotipo e recusa arquivo grande antes de enviar", async () => {
    fetchMock.mockImplementation(async () => new Response('{"visible": false}', { status: 200 }));
    const user = await openMenu();
    const field = screen.getByLabelText("Enviar logotipo");
    const big = new File([new Uint8Array(1024 * 1024 + 1)], "grande.png", { type: "image/png" });
    await user.upload(field, big);
    expect(screen.getByText(/limite de 1 MB/)).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
    await user.upload(field, new File(["x"], "logo.png", { type: "image/png" }));
    expect(await screen.findByText(/em verificação/)).toBeInTheDocument();
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("/api/bff/institution/branding/logo");
    expect(init.method).toBe("PUT");
    expect((init.body as FormData).get("file")).toBeInstanceOf(File);
  });

  it("voltar à cor padrão apaga a escolha", async () => {
    const user = await openMenu("#7a2438");
    await user.click(screen.getByRole("button", { name: "Verde-lousa" }));
    await user.click(screen.getByRole("button", { name: "Salvar cor" }));
    expect((fetchMock.mock.calls[0]?.[1] as RequestInit).method).toBe("DELETE");
  });
});
