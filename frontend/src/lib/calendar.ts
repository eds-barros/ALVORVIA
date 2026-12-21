/**
 * Grade mensal do calendário acadêmico. Datas no formato ISO (`AAAA-MM-DD`), sem fuso:
 * as contas usam UTC só como aritmética de dias, para não deslocar a data.
 */

const DAY_MS = 24 * 60 * 60 * 1000;

export const WEEK_HEADER = [
  { short: "Dom", label: "Domingo" },
  { short: "Seg", label: "Segunda-feira" },
  { short: "Ter", label: "Terça-feira" },
  { short: "Qua", label: "Quarta-feira" },
  { short: "Qui", label: "Quinta-feira" },
  { short: "Sex", label: "Sexta-feira" },
  { short: "Sáb", label: "Sábado" },
] as const;

const MONTHS = [
  "janeiro",
  "fevereiro",
  "março",
  "abril",
  "maio",
  "junho",
  "julho",
  "agosto",
  "setembro",
  "outubro",
  "novembro",
  "dezembro",
];

export interface Month {
  year: number;
  /** 1 a 12 */
  month: number;
}

function toUtc(iso: string): number {
  const [y, m, d] = iso.split("-").map(Number);
  return Date.UTC(y ?? 1970, (m ?? 1) - 1, d ?? 1);
}

function fromUtc(ms: number): string {
  return new Date(ms).toISOString().slice(0, 10);
}

export function monthOf(iso: string): Month {
  const [y, m] = iso.split("-").map(Number);
  return { year: y ?? 1970, month: m ?? 1 };
}

export function addMonths({ year, month }: Month, delta: number): Month {
  const index = year * 12 + (month - 1) + delta;
  return { year: Math.floor(index / 12), month: (index % 12) + 1 };
}

export function monthKey({ year, month }: Month): number {
  return year * 12 + month;
}

export function monthLabel({ year, month }: Month): string {
  const name = MONTHS[month - 1] ?? "";
  return `${name.charAt(0).toUpperCase()}${name.slice(1)} de ${year}`;
}

/** Semanas (domingo a sábado) que cobrem o mês, com os dias vizinhos para completar. */
export function monthWeeks({ year, month }: Month): string[][] {
  const first = Date.UTC(year, month - 1, 1);
  const start = first - new Date(first).getUTCDay() * DAY_MS;
  const last = Date.UTC(year, month, 0);
  const end = last + (6 - new Date(last).getUTCDay()) * DAY_MS;
  const weeks: string[][] = [];
  for (let day = start; day <= end; day += 7 * DAY_MS) {
    weeks.push(Array.from({ length: 7 }, (_, i) => fromUtc(day + i * DAY_MS)));
  }
  return weeks;
}

export function isWeekend(iso: string): boolean {
  const weekday = new Date(toUtc(iso)).getUTCDay();
  return weekday === 0 || weekday === 6;
}

interface Dated {
  start_date: string;
  end_date: string;
}

/** Eventos que ocupam o dia (início e fim inclusivos). */
export function eventsOn<T extends Dated>(events: readonly T[], iso: string): T[] {
  return events.filter((e) => e.start_date <= iso && iso <= e.end_date);
}

/** Mês inicial: o de hoje, se estiver no intervalo; senão, o do início do intervalo. */
export function initialMonth(today: string, from: string, to: string): Month {
  return monthOf(from <= today && today <= to ? today : from);
}
