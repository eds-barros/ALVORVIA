"use client";

import { ChevronRight } from "lucide-react";
import Link from "next/link";
import { type ReactNode, useState } from "react";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { CountUp } from "@/components/ui/count-up";
import type { components } from "@/lib/api/schema";
import { BANDS, formatPercent, monthPoints, niceMax, share, shortMoney } from "@/lib/charts";
import { formatMoney } from "@/lib/format";

type S = components["schemas"];

function ChartCard({
  title,
  description,
  href,
  cta,
  children,
}: {
  title: string;
  description: string;
  href: string;
  cta: string;
  children: ReactNode;
}) {
  return (
    <Card className="flex flex-col">
      <CardHeader>
        <CardTitle>{title}</CardTitle>
        <CardDescription>{description}</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-1 flex-col gap-4">
        <div className="flex flex-1 flex-col gap-4">{children}</div>
        <Link
          href={href}
          className="text-link inline-flex items-center gap-1 self-start text-sm font-medium hover:underline"
        >
          {cta}
          <ChevronRight aria-hidden className="size-4" />
        </Link>
      </CardContent>
    </Card>
  );
}

const Swatch = ({ color }: { color: string }) => (
  <span aria-hidden className="size-3 shrink-0 rounded-xs" style={{ background: color }} />
);

const RING = 2 * Math.PI * 48;

/** Rosca das faixas de desempenho. A legenda traz os números, então nada depende só da cor. */
export function PerformanceChart({ data }: { data: S["PerformanceChart"] }) {
  const parts = BANDS.map((band, i) => {
    const count = data.bands[i] ?? 0;
    const before = data.bands.slice(0, i).reduce((sum, n) => sum + n, 0);
    return {
      ...band,
      count,
      size: share(count, data.students),
      start: share(before, data.students),
    };
  });
  const shown = parts.filter((p) => p.count > 0);
  return (
    <ChartCard
      title="Desempenho acadêmico"
      description="Média de cada aluno nas etapas fechadas, em % da nota máxima."
      href="/app/academico/resultados"
      cta="Ver resultados"
    >
      {data.average_pct === null ? (
        <p className="text-text-muted text-sm">Nenhuma etapa com nota foi fechada neste período.</p>
      ) : (
        <div className="flex flex-wrap items-center gap-4">
          <div className="relative mx-auto size-32 shrink-0">
            <svg viewBox="0 0 120 120" aria-hidden className="size-full -rotate-90">
              {shown.map((p) => (
                <circle
                  key={p.label}
                  cx="60"
                  cy="60"
                  r="48"
                  fill="none"
                  strokeWidth="16"
                  stroke={p.color}
                  // Um vão de 2 unidades separa as faixas vizinhas.
                  strokeDasharray={`${Math.max((p.size / 100) * RING - (shown.length > 1 ? 2 : 0), 0.5)} ${RING}`}
                  strokeDashoffset={(-p.start / 100) * RING}
                >
                  <title>{`${p.label}: ${p.count}`}</title>
                </circle>
              ))}
            </svg>
            <p className="absolute inset-0 flex flex-col items-center justify-center">
              <span className="text-lg font-semibold tabular-nums">
                <CountUp value={formatPercent(Number(data.average_pct))} />
              </span>
              <span className="text-text-muted text-xs">Média geral</span>
            </p>
          </div>
          <ul aria-label="Alunos por faixa" className="flex min-w-48 flex-1 flex-col gap-2">
            {parts.map((p) => (
              <li key={p.label} className="flex items-center gap-3 text-sm">
                <Swatch color={p.color} />
                <span className="flex-1">
                  {p.label} <span className="text-text-muted block text-xs">{p.range}</span>
                </span>
                <span className="text-right tabular-nums">
                  <strong>{p.count}</strong>
                  <span className="text-text-muted block text-xs">{formatPercent(p.size)}</span>
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </ChartCard>
  );
}

const PLOT = { left: 100, right: 472, top: 10, bottom: 150 };

/** Barra com o topo arredondado e a base reta no eixo. */
function bar(x: number, width: number, height: number): string {
  const r = Math.min(4, height, width / 2);
  const y = PLOT.bottom - height;
  return `M${x} ${PLOT.bottom}V${y + r}q0 ${-r} ${r} ${-r}h${width - 2 * r}q${r} 0 ${r} ${r}V${PLOT.bottom}z`;
}

const SERIES = [
  { key: "expected", label: "Previsto", color: "var(--chart-blue)" },
  { key: "received", label: "Recebido", color: "var(--chart-good)" },
] as const;

/** Previsto e recebido nos últimos meses. O mês apontado (ou o atual) aparece por extenso acima das barras. */
export function RevenueChart({ rows }: { rows: S["FinanceMonth"][] }) {
  const points = monthPoints(rows);
  const [active, setActive] = useState<number | null>(null);
  const current = points[active ?? points.length - 1];
  const max = niceMax(Math.max(0, ...points.flatMap((p) => [p.expected, p.received])));
  const slot = (PLOT.right - PLOT.left) / Math.max(points.length, 1);
  const height = (value: number) => (Math.max(value, 0) / max) * (PLOT.bottom - PLOT.top);
  const width = Math.min(22, slot / 3);
  const empty = points.every((p) => p.expected === 0 && p.received === 0);
  return (
    <ChartCard
      title="Previsto e recebido"
      description="Parcelas que vencem e pagamentos que entraram em cada mês."
      href="/app/financeiro/inadimplencia"
      cta="Ver inadimplência"
    >
      {empty || !current ? (
        <p className="text-text-muted text-sm">Nenhuma parcela nos últimos seis meses.</p>
      ) : (
        <>
          <dl className="flex flex-wrap gap-x-8 gap-y-2">
            {SERIES.map((s) => (
              <div key={s.key}>
                <dt className="text-text-muted flex items-center gap-2 text-sm">
                  <Swatch color={s.color} />
                  {s.label} em {current.label}
                </dt>
                <dd className="text-lg font-bold tabular-nums">
                  <CountUp value={formatMoney(current[s.key])} />
                </dd>
              </div>
            ))}
          </dl>
          <svg
            viewBox="0 0 480 176"
            aria-hidden
            // Largura limitada: em tela larga, o desenho cresceria junto com o cartão.
            className="mx-auto w-full max-w-md"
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
                    className="text-[14px] max-sm:text-[17px]"
                    fill="var(--text-muted)"
                  >
                    {shortMoney((max / 4) * n)}
                  </text>
                </g>
              );
            })}
            {points.map((p, i) => {
              const x = PLOT.left + slot * i;
              const middle = x + slot / 2;
              return (
                <g key={p.label} onPointerEnter={() => setActive(i)}>
                  <rect
                    x={x}
                    y={PLOT.top}
                    width={slot}
                    height={PLOT.bottom - PLOT.top}
                    fill="var(--surface-muted)"
                    fillOpacity={active === i ? 0.7 : 0}
                  />
                  {height(p.expected) > 0 && (
                    <path
                      d={bar(middle - width - 1, width, height(p.expected))}
                      fill={SERIES[0].color}
                    />
                  )}
                  {height(p.received) > 0 && (
                    <path d={bar(middle + 1, width, height(p.received))} fill={SERIES[1].color} />
                  )}
                  <text
                    x={middle}
                    y={PLOT.bottom + 18}
                    textAnchor="middle"
                    className="text-[14px] max-sm:text-[17px]"
                    fill="var(--text-muted)"
                  >
                    {p.label}
                  </text>
                </g>
              );
            })}
          </svg>
          <table className="sr-only">
            <caption>Previsto e recebido por mês</caption>
            <thead>
              <tr>
                <th scope="col">Mês</th>
                <th scope="col">Previsto</th>
                <th scope="col">Recebido</th>
              </tr>
            </thead>
            <tbody>
              {points.map((p) => (
                <tr key={p.label}>
                  <th scope="row">{p.label}</th>
                  <td>{formatMoney(p.expected)}</td>
                  <td>{formatMoney(p.received)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </ChartCard>
  );
}

const ARC = Math.PI * 80;

/** Medidor da frequência média do período. */
export function AttendanceChart({ data }: { data: S["AttendanceChart"] }) {
  const pct = Number(data.attendance_pct ?? 0);
  const hours = (value: number) => value.toLocaleString("pt-BR", { maximumFractionDigits: 0 });
  const totals = [
    { label: "Presenças", value: Number(data.given) - Number(data.absent) },
    { label: "Faltas", value: Number(data.absent) - Number(data.justified) },
    { label: "Justificadas", value: Number(data.justified) },
  ];
  return (
    <ChartCard
      title="Frequência"
      description="Horas-aula com chamada no período. A falta justificada também conta como falta."
      href="/app/academico/alertas"
      cta="Ver alertas de faltas"
    >
      {data.attendance_pct === null ? (
        <p className="text-text-muted text-sm">Nenhuma chamada registrada neste período.</p>
      ) : (
        <>
          <div className="relative mx-auto w-full max-w-48">
            <svg viewBox="0 0 200 108" aria-hidden className="w-full">
              <path
                d="M20 100a80 80 0 0 1 160 0"
                fill="none"
                strokeWidth="16"
                stroke="var(--surface-muted)"
              />
              <path
                d="M20 100a80 80 0 0 1 160 0"
                fill="none"
                strokeWidth="16"
                stroke="var(--chart-good)"
                strokeDasharray={`${(pct / 100) * ARC} ${ARC * 2}`}
              />
            </svg>
            <p className="absolute inset-x-0 bottom-0 flex flex-col items-center">
              <span className="text-2xl font-semibold tabular-nums">
                <CountUp value={formatPercent(pct)} />
              </span>
              <span className="text-text-muted text-xs">Frequência média</span>
            </p>
          </div>
          <dl className="grid grid-cols-3 gap-2 text-center">
            {totals.map((t) => (
              <div key={t.label}>
                <dt className="text-text-muted text-xs">{t.label}</dt>
                <dd className="font-bold tabular-nums">
                  <CountUp value={hours(t.value)} />
                </dd>
              </div>
            ))}
          </dl>
        </>
      )}
    </ChartCard>
  );
}
