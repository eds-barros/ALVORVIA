import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { CountUp } from "@/components/ui/count-up";
import { StatusBadge } from "@/components/ui/status-badge";
import { absenceUsage, formatHours, formatPct } from "@/lib/academic";
import type { components } from "@/lib/api/schema";

/** Frequência do aluno em um período, para a família (RF-POR-002). */
export function PortalFrequencyCard({ item }: { item: components["schemas"]["PortalFrequency"] }) {
  const usage = absenceUsage(item.absent_hours, item.limit_hours);
  return (
    <Card>
      <CardHeader>
        <CardTitle>Frequência</CardTitle>
        <CardDescription>
          {[item.class_group_name, item.period_name].filter(Boolean).join(" · ")}
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <p className="flex flex-wrap items-center gap-2">
          <span className="text-3xl font-semibold tabular-nums">
            <CountUp value={formatPct(item.attendance_pct)} />
          </span>
          <span className="text-text-muted text-sm">
            de presença até agora (mínimo {formatPct(item.min_attendance_pct)})
          </span>
        </p>
        {Number(item.limit_hours) > 0 ? (
          <div className="flex flex-col items-start gap-1 text-sm">
            <StatusBadge tone={usage.tone}>{`${usage.pct}% do limite de faltas`}</StatusBadge>
            <span className="text-text-muted">
              {formatHours(item.absent_hours)} de {formatHours(item.limit_hours)} horas-aula no
              período letivo. Faltas justificadas também contam.
            </span>
          </div>
        ) : null}
        <ul aria-label="Faltas por disciplina" className="divide-border divide-y text-sm">
          {item.subjects.map((s) => (
            <li key={s.subject_name} className="flex items-center justify-between gap-3 py-2">
              <span className="font-medium">{s.subject_name}</span>
              <span className="text-right">
                {formatHours(s.absent_hours)} falta(s)
                {Number(s.justified_hours) > 0
                  ? `, ${formatHours(s.justified_hours)} justificada(s)`
                  : ""}
                <span className="text-text-muted block text-xs">
                  {s.attendance_pct === null
                    ? "Sem chamadas ainda"
                    : `${formatPct(s.attendance_pct)} em ${formatHours(s.given_hours)} horas-aula`}
                </span>
              </span>
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  );
}
