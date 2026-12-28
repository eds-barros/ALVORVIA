export interface Count {
  target: number;
  decimals: number;
  /** Texto do painel no ponto da contagem (0 = início, 1 = fim), no formato do original. */
  at: (progress: number) => string;
}

/** "R$ 1.170,50", "87,5%" ou "3": um só número, no formato brasileiro. */
const SINGLE_NUMBER = /^(\D*)(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d+))?(\D*)$/;

/** Separa o número do texto; nulo quando não há o que contar. */
export function parseCount(text: string): Count | null {
  const match = SINGLE_NUMBER.exec(text);
  if (!match) return null;
  const [, prefix = "", integer = "", fraction = "", suffix = ""] = match;
  const target = Number(`${integer.replaceAll(".", "")}.${fraction || "0"}`);
  if (target === 0) return null;
  const decimals = fraction.length;
  const format = new Intl.NumberFormat("pt-BR", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
    useGrouping: integer.includes("."),
  });
  return {
    target,
    decimals,
    at: (progress) => {
      if (progress >= 1) return text;
      // Desacelera no fim, como um cronômetro que chega ao valor.
      const eased = 1 - (1 - Math.max(progress, 0)) ** 2;
      const scale = 10 ** decimals;
      return `${prefix}${format.format(Math.floor(target * eased * scale) / scale)}${suffix}`;
    },
  };
}

/** Em milissegundos: números pequenos contam rápido; os grandes não passam de 2 s. */
export function countDuration({ target, decimals }: Pick<Count, "target" | "decimals">): number {
  return decimals > 0 ? 2000 : Math.min(2000, Math.max(800, target * 200));
}
