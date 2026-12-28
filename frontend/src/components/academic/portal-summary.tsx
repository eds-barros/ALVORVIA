import { CountUp } from "@/components/ui/count-up";
import { StatusBadge } from "@/components/ui/status-badge";
import { absenceUsage, formatFinal, formatPct } from "@/lib/academic";
import type { components } from "@/lib/api/schema";

type Current = NonNullable<components["schemas"]["PortalAcademicSummary"]["current"]>;

/** Metade do limite de faltas: a partir daqui o início do portal avisa. */
const WARN_PCT = 50;

/** Frequência e última nota no início do portal (T-401, RF-POR-002). */
export function PortalAcademicSummary({ current }: { current: Current }) {
  const usage = absenceUsage(current.absent_hours, current.limit_hours);
  const latest = current.latest_grade;
  return (
    <dl className="grid gap-4 sm:grid-cols-2">
      <div className="flex flex-col gap-1">
        <dt className="text-text-muted text-sm">Frequência</dt>
        <dd className="flex flex-wrap items-center gap-2">
          {current.attendance_pct === null ? (
            <span className="text-text text-sm">Ainda sem chamadas</span>
          ) : (
            <span className="text-text text-2xl font-semibold tabular-nums">
              <CountUp value={formatPct(current.attendance_pct)} />
            </span>
          )}
          {usage.pct >= WARN_PCT ? (
            <StatusBadge tone={usage.tone}>{`${usage.pct}% do limite de faltas`}</StatusBadge>
          ) : null}
        </dd>
      </div>
      <div className="flex flex-col gap-1">
        <dt className="text-text-muted text-sm">Última nota</dt>
        <dd className="text-text flex flex-col">
          {latest ? (
            <>
              <span className="text-2xl font-semibold tabular-nums">
                {latest.grade === null ? (
                  latest.concept || "Parecer"
                ) : (
                  <CountUp value={formatFinal(latest.grade)} />
                )}
              </span>
              <span className="text-text-muted text-sm">
                {latest.subject_name}, {latest.stage_name}
              </span>
            </>
          ) : (
            <span className="text-sm">Aparece quando a primeira etapa fechar</span>
          )}
        </dd>
      </div>
    </dl>
  );
}
