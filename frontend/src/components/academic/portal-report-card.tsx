"use client";

import { DownloadButton } from "@/components/academic/download-button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { StatusBadge } from "@/components/ui/status-badge";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  formatFinal,
  formatHours,
  formatPct,
  outcomeStatus,
  type ReportCard,
} from "@/lib/academic";

type Cell = ReportCard["subjects"][number]["stages"][number];

const cellText = (c: Cell) =>
  c.grade !== null ? formatFinal(c.grade) : c.concept || (c.report ? "Parecer" : "—");

/** Notas e faltas por etapa, com o boletim em PDF (T-403, HU-ACA-005). */
export function PortalReportCard({ card, studentId }: { card: ReportCard; studentId: string }) {
  const path = `academic/portal/students/${studentId}/report-cards/${card.enrollment_id}`;
  const closed = card.stages.filter((_, i) => card.subjects.some((s) => s.stages[i]?.is_closed));
  const result = card.result ? outcomeStatus(card.result) : null;
  const initial = result ? "ano" : (closed.at(-1)?.id ?? card.stages[0]?.id ?? "ano");
  return (
    <Card>
      <CardHeader>
        <CardTitle>Notas e boletim</CardTitle>
        <CardDescription>
          {[card.class_group_name, card.period_name].filter(Boolean).join(" · ")}
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <Tabs defaultValue={initial}>
          <TabsList aria-label="Etapas">
            {card.stages.map((s) => (
              <TabsTrigger key={s.id} value={s.id}>
                {s.name}
              </TabsTrigger>
            ))}
            {result ? <TabsTrigger value="ano">Ano</TabsTrigger> : null}
          </TabsList>
          {card.stages.map((stage, i) => (
            <TabsContent key={stage.id} value={stage.id} className="flex flex-col gap-4">
              <ul aria-label={`Notas de ${stage.name}`} className="divide-border divide-y text-sm">
                {card.subjects.map((s) => {
                  const cell = s.stages[i]!;
                  return (
                    <li key={s.subject_name} className="flex flex-col gap-1 py-2">
                      <span className="flex items-center justify-between gap-3">
                        <span className="font-medium">{s.subject_name}</span>
                        <span className="text-right">
                          <span className="font-semibold tabular-nums">
                            {cell.is_closed ? cellText(cell) : "—"}
                          </span>
                          <span className="text-text-muted block text-xs">
                            {cell.is_closed
                              ? `${formatHours(cell.absent_hours ?? 0)} falta(s)`
                              : "Etapa ainda não fechada"}
                          </span>
                        </span>
                      </span>
                      {cell.recovery_score !== null ? (
                        <span className="text-text-muted text-xs">
                          Recuperação: {formatFinal(cell.recovery_score)}
                        </span>
                      ) : null}
                      {cell.report ? (
                        <span className="whitespace-pre-line">{cell.report}</span>
                      ) : null}
                    </li>
                  );
                })}
              </ul>
              {closed.includes(stage) ? (
                <DownloadButton
                  size="lg"
                  path={`${path}?stage_id=${stage.id}`}
                  filename={`boletim-${stage.name}.pdf`}
                >
                  Baixar boletim (PDF)
                </DownloadButton>
              ) : null}
            </TabsContent>
          ))}
          {result ? (
            <TabsContent value="ano" className="flex flex-col gap-4">
              <p className="flex flex-wrap items-center gap-2 text-sm">
                <StatusBadge tone={result.tone}>{result.label}</StatusBadge>
                <span className="text-text-muted">
                  Frequência no ano: {formatPct(card.attendance_pct)}
                </span>
              </p>
              <ul aria-label="Resultado do ano" className="divide-border divide-y text-sm">
                {card.subjects.map((s) => {
                  const f = s.final;
                  if (!f) return null;
                  const status = outcomeStatus(f.status);
                  return (
                    <li
                      key={s.subject_name}
                      className="flex items-center justify-between gap-3 py-2"
                    >
                      <span>
                        <span className="font-medium">{s.subject_name}</span>
                        <span className="text-text-muted block text-xs">
                          {status.label} · {formatHours(f.absent_hours)} falta(s)
                          {f.exam_score !== null
                            ? ` · recuperação final ${formatFinal(f.exam_score)}`
                            : ""}
                        </span>
                      </span>
                      <span className="font-semibold tabular-nums">
                        {f.concept || formatFinal(f.final_average)}
                      </span>
                    </li>
                  );
                })}
              </ul>
              <DownloadButton size="lg" path={path} filename="boletim-ano.pdf">
                Baixar boletim (PDF)
              </DownloadButton>
            </TabsContent>
          ) : null}
        </Tabs>
      </CardContent>
    </Card>
  );
}
