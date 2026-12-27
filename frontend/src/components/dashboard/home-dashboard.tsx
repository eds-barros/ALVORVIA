import { CalendarDays, CheckCircle2, ChevronRight, ListChecks } from "lucide-react";
import Link from "next/link";
import type { ReactNode } from "react";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { StatusBadge } from "@/components/ui/status-badge";
import { type Dashboard, relativeDay, UPCOMING_DAYS } from "@/lib/dashboard";
import { formatDate } from "@/lib/format";
import { eventKindLabel } from "@/lib/institution";
import { cn } from "@/lib/utils";

const TONE_LABEL = { danger: "Urgente", warning: "Atenção", info: "Para hoje" } as const;

export interface HomeDashboardProps {
  dashboard: Dashboard;
  today: string;
  /** Fontes que falharam ao carregar; o painel mostra o restante e avisa. */
  unavailable: string[];
  /** O perfil consulta o calendário; sem isso o bloco de eventos não aparece. */
  showEvents: boolean;
  /** Gráficos, carregados à parte para não atrasar as pendências. */
  charts?: ReactNode;
}

/** Painel da tela de início: o que fazer agora, indicadores e próximos eventos. */
export function HomeDashboard({
  dashboard,
  today,
  unavailable,
  showEvents,
  charts,
}: HomeDashboardProps) {
  const { actions, kpis, upcoming } = dashboard;
  return (
    <div className="flex flex-col gap-6">
      {kpis.length > 0 && (
        <ul
          aria-label="Indicadores"
          className="border-border bg-border flex flex-wrap gap-px overflow-hidden rounded-lg border"
        >
          {kpis.map((kpi) => (
            <li
              key={kpi.key}
              // Cresce para a última linha não deixar um vão na grade.
              className={cn(
                "bg-surface grow max-sm:basis-2/5",
                kpis.length > 4 ? "sm:basis-60 min-[112.5rem]:basis-52" : "sm:basis-44",
              )}
            >
              <Link
                href={kpi.href}
                className="hover:bg-surface-muted block h-full p-4 transition-colors focus-visible:-outline-offset-2 sm:p-5"
              >
                <span className="text-text-muted block text-sm">{kpi.label}</span>
                <span className="text-text font-display block py-1 text-xl font-semibold tabular-nums sm:text-3xl">
                  {kpi.value}
                </span>
                <span className="text-text-muted block text-xs">{kpi.hint}</span>
              </Link>
            </li>
          ))}
        </ul>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <Card className={showEvents ? "lg:col-span-2" : "lg:col-span-3"}>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <ListChecks aria-hidden className="size-5" />O que precisa da sua atenção
            </CardTitle>
            <CardDescription>
              {actions.length === 0
                ? "Nenhuma pendência no momento."
                : `${actions.length} ${actions.length === 1 ? "pendência" : "pendências"}, das mais urgentes para as demais.`}
            </CardDescription>
          </CardHeader>
          <CardContent>
            {actions.length === 0 ? (
              <p className="text-success flex items-center gap-2 text-sm">
                <CheckCircle2 aria-hidden className="size-4" />
                Tudo em dia. Bom trabalho!
              </p>
            ) : (
              <ul className="divide-border divide-y">
                {actions.map((item) => (
                  <li key={item.key} className="flex flex-wrap items-start gap-3 py-3">
                    <StatusBadge tone={item.tone} className="mt-0.5 shrink-0">
                      {TONE_LABEL[item.tone]}
                    </StatusBadge>
                    <div className="min-w-0 flex-1 max-sm:basis-2/3">
                      <p className="text-text font-medium">{item.title}</p>
                      {item.detail && <p className="text-text-muted text-sm">{item.detail}</p>}
                    </div>
                    <Link
                      href={item.href}
                      className="text-link inline-flex items-center gap-1 text-sm font-medium hover:underline max-sm:w-full"
                    >
                      {item.cta}
                      <ChevronRight aria-hidden className="size-4" />
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>

        {showEvents && (
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <CalendarDays aria-hidden className="size-5" />
                Próximos eventos
              </CardTitle>
              <CardDescription>Calendário dos próximos {UPCOMING_DAYS} dias.</CardDescription>
            </CardHeader>
            <CardContent>
              {upcoming.length === 0 ? (
                <p className="text-text-muted text-sm">Nenhum evento no período.</p>
              ) : (
                <ul className="flex flex-col gap-3">
                  {upcoming.slice(0, 6).map((event) => (
                    <li key={event.id} className="flex flex-col gap-0.5">
                      <span className="text-text text-sm font-medium">{event.title}</span>
                      <span className="text-text-muted text-xs">
                        {relativeDay(today, event.start_date)} · {formatDate(event.start_date)}
                        {event.end_date !== event.start_date && ` a ${formatDate(event.end_date)}`}
                        {` · ${eventKindLabel(event.kind)}`}
                      </span>
                      {event.suspends_classes && (
                        <StatusBadge tone="warning" className="self-start">
                          Sem aula
                        </StatusBadge>
                      )}
                    </li>
                  ))}
                </ul>
              )}
              <Link
                href="/app/calendario"
                className="text-link mt-4 inline-flex items-center gap-1 text-sm font-medium hover:underline"
              >
                Abrir calendário
                <ChevronRight aria-hidden className="size-4" />
              </Link>
            </CardContent>
          </Card>
        )}
      </div>

      {charts}

      {unavailable.length > 0 && (
        <p role="status" className="text-text-muted text-xs">
          Não foi possível carregar: {unavailable.join(", ")}. Atualize a página para tentar de
          novo.
        </p>
      )}
    </div>
  );
}
