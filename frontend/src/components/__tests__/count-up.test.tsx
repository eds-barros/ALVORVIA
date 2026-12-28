import { act, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { CountUp } from "@/components/ui/count-up";
import { countDuration, parseCount } from "@/lib/count-up";

describe("parseCount", () => {
  it.each([
    ["3", 3, 0],
    ["1.234", 1234, 0],
    ["R$ 1.170,50", 1170.5, 2],
    ["87,5%", 87.5, 1],
    ["200 h", 200, 0],
  ])("lê %s", (text, target, decimals) => {
    expect(parseCount(text)).toMatchObject({ target, decimals });
    expect(parseCount(text)?.at(1)).toBe(text);
  });

  it.each(["—", "Parecer", "0", "R$ 0,00", "3 de 5", "27/12/2026"])("não conta %s", (text) => {
    expect(parseCount(text)).toBeNull();
  });

  it("começa no zero e mantém o formato no caminho", () => {
    const count = parseCount("R$ 9.506,90");
    expect(count?.at(0)).toBe("R$ 0,00");
    expect(count?.at(0.5)).toBe("R$ 7.130,17");
  });

  it("limita a duração", () => {
    expect(countDuration({ target: 1, decimals: 0 })).toBe(800);
    expect(countDuration({ target: 100000, decimals: 0 })).toBe(2000);
  });
});

describe("CountUp", () => {
  let reveal: () => void;
  let frames: FrameRequestCallback[];
  let reduced: boolean;
  const tick = (now: number) => act(() => frames.splice(0).forEach((f) => f(now)));

  beforeEach(() => {
    frames = [];
    reduced = false;
    vi.stubGlobal("requestAnimationFrame", (f: FrameRequestCallback) => frames.push(f));
    vi.stubGlobal("cancelAnimationFrame", () => (frames = []));
    vi.stubGlobal("matchMedia", () => ({ matches: reduced }));
    // O CSS não roda no jsdom: o valor começa oculto, como no navegador.
    vi.stubGlobal("getComputedStyle", () => ({ opacity: "0" }));
    vi.stubGlobal(
      "IntersectionObserver",
      class {
        constructor(callback: (entries: { isIntersecting: boolean }[]) => void) {
          reveal = () => callback([{ isIntersecting: true }]);
        }
        observe() {}
        disconnect() {}
      },
    );
  });
  afterEach(() => vi.unstubAllGlobals());

  it("conta do zero ao valor quando aparece na tela", () => {
    const { container } = render(<CountUp value={100} />);
    expect(container).toHaveTextContent("100");
    reveal();
    tick(0);
    expect(container).toHaveTextContent(/^0$/);
    tick(1000);
    expect(container).toHaveTextContent(/^75$/);
    tick(2000);
    expect(container).toHaveTextContent(/^100$/);
    expect(frames).toHaveLength(0);
  });

  it("conta de novo quando o valor muda no meio da contagem", () => {
    const { container, rerender } = render(<CountUp value={100} />);
    reveal();
    tick(0);
    rerender(<CountUp value={40} />);
    reveal();
    tick(0);
    tick(5000);
    expect(container).toHaveTextContent(/^40$/);
  });

  it("não volta a zero quando a página lenta já mostrou o valor", () => {
    vi.stubGlobal("getComputedStyle", () => ({ opacity: "1" }));
    const { container } = render(<CountUp value={100} />);
    reveal();
    expect(frames).toHaveLength(0);
    expect(container).toHaveTextContent(/^100$/);
  });

  it("mostra o valor direto com movimento reduzido", () => {
    reduced = true;
    render(<CountUp value="R$ 870,00" />);
    expect(screen.getByText("R$ 870,00")).toHaveAttribute("data-count-up", "shown");
    expect(frames).toHaveLength(0);
  });
});
