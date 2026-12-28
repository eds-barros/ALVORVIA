"use client";

import { ClipboardCheck } from "lucide-react";
import { useState } from "react";

import { ReasonField } from "@/components/academic/reason-field";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { InlineAlert } from "@/components/ui/inline-alert";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import {
  formatFinal,
  formatGrade,
  outcomeStatus,
  sectionTitle,
  type ExamSheet,
} from "@/lib/academic";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { formatDate } from "@/lib/format";
import { cn } from "@/lib/utils";

/** Nota com vírgula ou ponto, de 0 ao máximo; vazio apaga; `undefined` quando é inválida. */
function parse(text: string, max: string): string | null | undefined {
  const raw = text.trim().replace(",", ".");
  if (!raw) return null;
  return /^\d{1,4}(\.\d{1,2})?$/.test(raw) && Number(raw) <= Number(max) ? raw : undefined;
}

/** Recuperação final ou exame, só de quem ficou abaixo da média do ano (RF-ACA-006). */
export function ExamSheetScreen({
  initial,
  base,
  list,
}: {
  initial: ExamSheet;
  /** Rota do diário na área atual. */
  base: string;
  list: { label: string; href: string };
}) {
  const { run, pending, error } = useAction();
  const [sheet, setSheet] = useState(initial);
  const [edits, setEdits] = useState<Record<string, string>>({});
  const [reason, setReason] = useState("");
  const [saved, setSaved] = useState(false);
  const { section, stage, rows } = sheet;
  const max = sheet.max_value ?? "10";
  const changed = Object.entries(edits);
  const invalid = changed.filter(([, text]) => parse(text, max) === undefined).length;

  async function save() {
    const scores = changed.map(([id, text]) => ({ id, value: parse(text, max) ?? null }));
    const result = await run(
      () =>
        bff<ExamSheet>("PUT", `academic/sections/${section.id}/final-recovery`, { scores, reason }),
      { refresh: false },
    );
    if (!result.ok) return;
    setSheet(result.data);
    setEdits({});
    setSaved(true);
  }

  return (
    <>
      <PageHeader
        title="Recuperação final"
        description={[sectionTitle(section), section.unit_name].join(" · ")}
        breadcrumbs={[
          list,
          { label: sectionTitle(section), href: base },
          { label: "Notas e fechamento", href: `${base}/notas` },
          { label: "Recuperação final" },
        ]}
      />
      <div className="flex flex-col gap-5">
        {stage ? (
          <p className="text-text-muted text-sm">
            {stage.name}: {formatDate(stage.start_date)} a {formatDate(stage.end_date)} ·
            lançamentos até {formatDate(stage.entry_deadline)}
          </p>
        ) : null}
        {!sheet.can_edit && sheet.locked_reason ? (
          <InlineAlert tone="info" title="Somente consulta">
            {sheet.locked_reason}
          </InlineAlert>
        ) : null}
        {rows.length === 0 ? (
          <EmptyState
            icon={ClipboardCheck}
            title={
              sheet.result_status === "open"
                ? "Resultado ainda não apurado"
                : "Nenhum aluno em recuperação final"
            }
            description={
              sheet.result_status === "open"
                ? "Os alunos aparecem aqui depois que a Secretaria apurar o resultado da turma."
                : "Todos alcançaram a média do ano nesta disciplina."
            }
          />
        ) : (
          <>
            <p className="text-sm">
              Nota mínima depois da recuperação: {formatFinal(sheet.passing_grade)}. Deixe em branco
              para não lançar.
            </p>
            <Table caption="Recuperação final">
              <THead>
                <tr>
                  <Th>Aluno</Th>
                  <Th className="text-center">Média do ano</Th>
                  <Th className="text-center">
                    Recuperação
                    <span className="block text-xs font-normal">até {formatGrade(max)}</span>
                  </Th>
                  <Th className="text-center">Nota final</Th>
                  <Th>Situação</Th>
                </tr>
              </THead>
              <TBody>
                {rows.map((r) => {
                  const text =
                    edits[r.id] ?? (r.exam_score === null ? "" : formatGrade(r.exam_score));
                  const dirty = r.id in edits;
                  const status = outcomeStatus(r.status);
                  return (
                    <tr key={r.id}>
                      <Td>
                        <span className="font-medium">{r.student_name}</span>
                        <span className="text-text-muted block text-xs">
                          RA {r.registration_number}
                        </span>
                      </Td>
                      <Td className="text-center align-middle">{formatFinal(r.year_average)}</Td>
                      <Td className="text-center align-middle">
                        {sheet.can_edit ? (
                          <input
                            aria-label={`Recuperação final de ${r.student_name}`}
                            aria-invalid={parse(text, max) === undefined ? true : undefined}
                            value={text}
                            inputMode="decimal"
                            autoComplete="off"
                            maxLength={7}
                            onChange={(e) => {
                              setSaved(false);
                              setEdits((old) => ({ ...old, [r.id]: e.target.value }));
                            }}
                            className={cn(
                              "border-outline bg-surface text-text aria-[invalid=true]:border-danger h-11 w-20 rounded-full border px-2 text-center text-base sm:h-9",
                              dirty && "border-brand",
                            )}
                          />
                        ) : (
                          text || "—"
                        )}
                      </Td>
                      <Td className="text-center align-middle font-semibold">
                        {dirty ? "…" : formatFinal(r.final_average)}
                      </Td>
                      <Td className="align-middle">
                        {dirty ? (
                          <span className="text-text-muted">Por salvar</span>
                        ) : (
                          <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
                        )}
                      </Td>
                    </tr>
                  );
                })}
              </TBody>
            </Table>
          </>
        )}
        {error ? (
          <InlineAlert tone="danger" title="Não foi possível salvar">
            {error.detail}
          </InlineAlert>
        ) : null}
        {saved ? <InlineAlert tone="success" title="Notas salvas." /> : null}
        {changed.length > 0 ? (
          <div className="border-border bg-surface shadow-2 sticky bottom-20 z-20 flex flex-col gap-3 rounded-md border p-4 md:bottom-4">
            {sheet.needs_reason ? (
              <ReasonField id="exam-reason" value={reason} onChange={setReason} />
            ) : null}
            <div className="flex flex-wrap items-center gap-2">
              <p className="mr-auto text-sm max-sm:w-full" aria-live="polite">
                {invalid > 0
                  ? `${invalid} nota(s) inválida(s): use de 0 a ${formatGrade(max)}.`
                  : `${changed.length} alteração(ões) por salvar.`}
              </p>
              <Button variant="ghost" size="lg" onClick={() => setEdits({})}>
                Descartar
              </Button>
              <Button
                size="lg"
                loading={pending}
                disabled={invalid > 0 || (sheet.needs_reason && !reason.trim())}
                onClick={() => void save()}
              >
                Salvar
              </Button>
            </div>
          </div>
        ) : null}
      </div>
    </>
  );
}
