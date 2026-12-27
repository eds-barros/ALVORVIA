"use client";

import { useState } from "react";

import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import { niceMax, share, shortMoney } from "@/lib/charts";
import { formatMoney } from "@/lib/format";
import { flowPoints, type CashFlow } from "@/lib/payables";
import { cn } from "@/lib/utils";

const PLOT = { left: 100, right: 712, top: 10, bottom: 190 };
const IN = "var(--chart-good)";
const OUT = "var(--chart-blue)";
/** Parte ainda prevista: a mesma cor, mais clara, com contorno. */
const EXPECTED = { fillOpacity: 0.3, strokeWidth: 1.5 };

function Legend({ color, expected, label }: { color: string; expected?: boolean; label: string }) {
  return (
    <li className="flex items-center gap-2">
      <svg aria-hidden viewBox="0 0 12 12" className="size-3">
        <rect
          x="1"
          y="1"
          width="10"
          height="10"
          rx="2"
          fill={color}
          stroke={color}
          fillOpacity={expected ? EXPECTED.fillOpacity : 1}
        />
      </svg>
      {label}
    </li>
  );
}

/** Entradas e saídas por mês: embaixo, o que já aconteceu; em cima, o que ainda vence. */
export function CashFlowChart({ months }: { months: CashFlow["months"] }) {
  const points = flowPoints(months);
  const [active, setActive] = useState<number | null>(null);
  const top = Math.max(0, ...points.flatMap((p) => [p.received + p.toReceive, p.paid + p.toPay]));
  const max = niceMax(top);
  const slot = (PLOT.right - PLOT.left) / Math.max(points.length, 1);
  const width = 28;
  const size = (value: number) => (Math.max(value, 0) / max) * (PLOT.bottom - PLOT.top);

  function column(x: number, done: number, expected: number, color: string) {
    const low = size(done);
    const high = size(expected);
    // Vão de 2 unidades entre as duas partes.
    const gap = low > 0 && high > 2 ? 2 : 0;
    return (
      <>
        {low > 0 ? (
          <rect x={x} y={PLOT.bottom - low} width={width} height={low} rx={2} fill={color} />
        ) : null}
        {high > 0 ? (
          <rect
            x={x + 0.75}
            y={PLOT.bottom - low - high + 0.75}
            width={width - 1.5}
            height={Math.max(high - gap - 0.75, 0.5)}
            rx={2}
            fill={color}
            stroke={color}
            {...EXPECTED}
          />
        ) : null}
      </>
    );
  }

  return (
    <figure className="flex flex-col gap-3">
      <ul className="flex flex-wrap gap-x-6 gap-y-1 text-sm" aria-hidden>
        <Legend color={IN} label="Recebido" />
        <Legend color={IN} expected label="A receber" />
        <Legend color={OUT} label="Pago" />
        <Legend color={OUT} expected label="A pagar" />
      </ul>
      <svg
        viewBox="0 0 720 216"
        aria-hidden
        className="w-full max-w-3xl"
        onPointerLeave={() => setActive(null)}
      >
        {[0, 1, 2, 3, 4].map((n) => {
          const y = PLOT.bottom - (n / 4) * (PLOT.bottom - PLOT.top);
          return (
            <g key={n}>
              <line
                x1={PLOT.left}
                x2={PLOT.right}
                y1={y}
                y2={y}
                stroke="var(--border)"
                strokeOpacity={n ? 0.5 : 1}
              />
              <text
                x={PLOT.left - 8}
                y={y + 4}
                textAnchor="end"
                className="text-[13px] max-sm:text-[22px]"
                fill="var(--text-muted)"
              >
                {shortMoney((max / 4) * n)}
              </text>
            </g>
          );
        })}
        {points.map((p, i) => {
          const middle = PLOT.left + slot * i + slot / 2;
          return (
            <g key={p.label} onPointerEnter={() => setActive(i)}>
              <title>
                {`${p.label}: entradas ${formatMoney(p.received + p.toReceive)}, saídas ${formatMoney(p.paid + p.toPay)}`}
              </title>
              <rect
                x={PLOT.left + slot * i}
                y={PLOT.top}
                width={slot}
                height={PLOT.bottom - PLOT.top}
                fill="var(--surface-muted)"
                fillOpacity={active === i ? 0.7 : 0}
              />
              {column(middle - width - 1, p.received, p.toReceive, IN)}
              {column(middle + 1, p.paid, p.toPay, OUT)}
              <text
                x={middle}
                y={PLOT.bottom + 20}
                textAnchor="middle"
                className="text-[13px] max-sm:text-[22px]"
                fill="var(--text-muted)"
              >
                {p.label}
              </text>
            </g>
          );
        })}
      </svg>
    </figure>
  );
}

/** Os mesmos números do gráfico, com o saldo previsto do mês. */
export function CashFlowTable({
  months,
  currentMonth,
}: {
  months: CashFlow["months"];
  /** Mês atual (AAAA-MM). */
  currentMonth: string;
}) {
  const points = flowPoints(months);
  return (
    <Table caption="Fluxo de caixa por mês">
      <THead>
        <tr>
          <Th>Mês</Th>
          <Th className="text-right">Recebido</Th>
          <Th className="text-right">A receber</Th>
          <Th className="text-right">Pago</Th>
          <Th className="text-right">A pagar</Th>
          <Th className="text-right">Saldo previsto</Th>
        </tr>
      </THead>
      <TBody>
        {points.map((p, i) => (
          <tr key={p.label}>
            <Td className="font-medium whitespace-nowrap">
              {p.label}
              {months[i]?.month.startsWith(currentMonth) ? (
                <span className="text-text-muted block text-xs font-normal">Mês atual</span>
              ) : null}
            </Td>
            {[p.received, p.toReceive, p.paid, p.toPay].map((value, n) => (
              <Td key={n} className="text-right whitespace-nowrap tabular-nums">
                {formatMoney(value)}
              </Td>
            ))}
            <Td
              className={cn(
                "text-right font-semibold whitespace-nowrap tabular-nums",
                p.projected < 0 && "text-danger",
              )}
            >
              {formatMoney(p.projected)}
            </Td>
          </tr>
        ))}
      </TBody>
    </Table>
  );
}

/** Despesas do período por categoria, da maior para a menor. */
export function ExpensesByCategory({ items }: { items: CashFlow["categories"] }) {
  const total = items.reduce((sum, x) => sum + Number(x.amount), 0);
  const max = Math.max(0, ...items.map((x) => Number(x.amount)));
  return (
    <ul className="flex flex-col gap-3">
      {items.map((x) => (
        <li key={x.name} className="text-sm">
          <span className="flex justify-between gap-4">
            <span>{x.name}</span>
            <span className="whitespace-nowrap tabular-nums">
              <strong>{formatMoney(x.amount)}</strong>{" "}
              <span className="text-text-muted">{Math.round(share(Number(x.amount), total))}%</span>
            </span>
          </span>
          <span aria-hidden className="bg-surface-muted mt-1 block h-2 rounded-sm">
            <span
              className="block h-2 rounded-sm"
              style={{ width: `${share(Number(x.amount), max)}%`, background: OUT }}
            />
          </span>
        </li>
      ))}
    </ul>
  );
}
