/** Lado do azulejo e do bloco que se repete, em unidades do desenho. */
const SIDE = 100;
const BLOCK = 6;

/** Tons do painel, todos tirados da cor da escola: do fundo ao mais claro. */
const TONES = [
  "color-mix(in oklab, var(--brand-primary) 84%, black)",
  "var(--brand-primary)",
  "color-mix(in oklab, var(--brand-primary) 84%, white)",
] as const;

/** Desenho de cada azulejo: peça, giro (em quartos de volta) e tom. Composto à mão, sem sorteio. */
const WALL = [
  "a01 b12 c20 a30 d01 b21",
  "c11 a22 a02 d10 b30 a11",
  "b20 d01 a11 c02 a22 c10",
  "a31 a10 b02 a21 c11 d02",
  "d12 c31 a20 b01 a10 a32",
  "a00 b11 d21 a12 b22 c01",
].map((row) => row.split(" "));

function Piece({ kind, fill }: { kind: string; fill: string }) {
  switch (kind) {
    case "a": // quarto de círculo cheio
      return <path d="M0 0H100A100 100 0 0 1 0 100Z" fill={fill} />;
    case "b": // arco
      return <path d="M50 0H100A100 100 0 0 1 0 100V50A50 50 0 0 0 50 0Z" fill={fill} />;
    case "c": // folha
      return <path d="M0 0A100 100 0 0 1 100 100A100 100 0 0 1 0 0Z" fill={fill} />;
    default: // meia-lua
      return <path d="M0 50A50 50 0 0 1 100 50Z" fill={fill} />;
  }
}

/** Parede de azulejos geométricos na cor da escola, à maneira dos painéis modernistas brasileiros. */
export function TileWall() {
  const size = SIDE * BLOCK;
  return (
    <div aria-hidden="true" className="fixed inset-0">
      <svg className="size-full">
        <pattern
          id="azulejos"
          width={size}
          height={size}
          patternUnits="userSpaceOnUse"
          patternTransform="scale(1.2)"
        >
          <rect width={size} height={size} fill={TONES[0]} />
          {WALL.flatMap((row, y) =>
            row.map((code, x) => (
              <g
                key={`${x}-${y}`}
                transform={`translate(${x * SIDE} ${y * SIDE}) rotate(${Number(code[1]) * 90} 50 50)`}
              >
                <Piece kind={code[0] ?? ""} fill={TONES[Number(code[2])] ?? TONES[1]} />
              </g>
            )),
          )}
        </pattern>
        <rect width="100%" height="100%" fill="url(#azulejos)" />
      </svg>
      <div className="absolute inset-0 bg-(--tile-veil)" />
    </div>
  );
}
