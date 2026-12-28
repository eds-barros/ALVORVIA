"use client";

import { useEffect, useRef } from "react";

import { countDuration, parseCount } from "@/lib/count-up";

/**
 * Número de painel que conta do zero até o valor quando aparece na tela.
 *
 * O servidor já entrega o valor final: sem JavaScript, com movimento reduzido ou
 * com um texto que não é um número só, nada se move.
 */
export function CountUp({ value }: { value: string | number }) {
  const text = String(value);
  const ref = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    const node = ref.current;
    if (!node) return;
    const show = (content: string) => {
      node.textContent = content;
      node.dataset.countUp = "shown";
    };
    const count = parseCount(text);
    if (
      !count ||
      typeof IntersectionObserver === "undefined" ||
      typeof window.matchMedia !== "function" ||
      window.matchMedia("(prefers-reduced-motion: reduce)").matches
    ) {
      show(text);
      return;
    }

    // Página lenta: o CSS já revelou o valor. Se ele está à vista, não volta a zero.
    let revealed = node.dataset.countUp === "pending" && getComputedStyle(node).opacity === "1";
    let frame = 0;
    const observer = new IntersectionObserver((entries) => {
      if (!entries.some((entry) => entry.isIntersecting)) {
        revealed = false;
        return;
      }
      observer.disconnect();
      if (revealed) {
        show(text);
        return;
      }
      // Reserva a largura final para o texto ao lado não andar durante a contagem.
      node.style.minWidth = `${node.getBoundingClientRect().width}px`;
      const duration = countDuration(count);
      let start: number | null = null;
      const step = (now: number) => {
        start ??= now;
        const progress = Math.min((now - start) / duration, 1);
        if (progress === 1) {
          show(text);
          node.style.minWidth = "";
          return;
        }
        show(count.at(progress));
        frame = requestAnimationFrame(step);
      };
      frame = requestAnimationFrame(step);
    });
    observer.observe(node);
    return () => {
      observer.disconnect();
      cancelAnimationFrame(frame);
      node.style.minWidth = "";
    };
  }, [text]);

  return (
    <span ref={ref} data-count-up="pending" className="inline-block">
      {text}
    </span>
  );
}
