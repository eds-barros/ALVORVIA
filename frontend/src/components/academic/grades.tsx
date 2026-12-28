"use client";

import { ClipboardList, Lock, LockOpen, Plus, Users } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { AssessmentDialog } from "@/components/academic/assessment-dialog";
import { GradeTable } from "@/components/academic/grade-table";
import { ReasonField } from "@/components/academic/reason-field";
import { RecordList, type RecordEdit } from "@/components/academic/record-list";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { InlineAlert } from "@/components/ui/inline-alert";
import { StatusBadge } from "@/components/ui/status-badge";
import { closureStatus, parseGrade, sectionTitle, type GradeSheet } from "@/lib/academic";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { formatDate } from "@/lib/format";
import { cn } from "@/lib/utils";

type Target = GradeSheet["assessments"][number] | "regular" | "recovery";

/** Notas, conceitos ou pareceres da etapa, com fechamento e reabertura (T-304, T-305). */
export function GradesScreen({
  initial,
  base,
  list,
}: {
  initial: GradeSheet;
  /** Rota do diário na área atual: `/app/professor/turmas/<id>`. */
  base: string;
  list: { label: string; href: string };
}) {
  const { run, pending, error, setError } = useAction();
  // Toda mutação devolve a grade recalculada; a tela troca os dados sem recarregar a página.
  const [sheet, setSheet] = useState(initial);
  const [scores, setScores] = useState<Record<string, string>>({});
  const [records, setRecords] = useState<Record<string, RecordEdit>>({});
  const [reason, setReason] = useState("");
  const [notice, setNotice] = useState("");
  const [target, setTarget] = useState<Target | null>(null);
  const [action, setAction] = useState<"closing" | "reopening" | null>(null);

  const { section, stage, scheme, assessments, rows } = sheet;
  const status = closureStatus(sheet.status);
  const changed = Object.keys(scores).length + Object.keys(records).length;
  const maxOf = new Map(assessments.map((a) => [a.id, a.max_score]));
  const invalid = Object.entries(scores).filter(
    ([key, text]) => !parseGrade(text, maxOf.get(key.split(":")[0]!) ?? "0"),
  ).length;
  const numeric = scheme?.kind === "numeric";
  const below = rows.filter((r) => r.is_below).length;

  useEffect(() => {
    if (changed === 0) return;
    const warn = (event: BeforeUnloadEvent) => event.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [changed]);

  function apply(next: GradeSheet, message: string) {
    setSheet(next);
    setNotice(message);
  }

  function discard() {
    setScores({});
    setRecords({});
    setError(null);
  }

  async function save() {
    const body = {
      stage_id: stage.id,
      scores: Object.entries(scores).map(([key, text]) => {
        const [assessment_id, section_enrollment_id] = key.split(":");
        return {
          assessment_id,
          section_enrollment_id,
          ...parseGrade(text, maxOf.get(assessment_id!) ?? "0"),
        };
      }),
      records: Object.entries(records).map(([section_enrollment_id, value]) => ({
        section_enrollment_id,
        ...value,
      })),
      reason,
    };
    const result = await run(
      () => bff<GradeSheet>("PUT", `academic/sections/${section.id}/grades`, body),
      { refresh: false },
    );
    if (!result.ok) return;
    discard();
    apply(result.data, "Lançamentos salvos.");
  }

  async function confirm() {
    const result = await run(
      () =>
        bff<GradeSheet>("POST", `academic/sections/${section.id}/${action}`, {
          stage_id: stage.id,
          reason,
        }),
      { refresh: false },
    );
    if (!result.ok) return;
    setAction(null);
    setReason("");
    apply(
      result.data,
      action === "closing" ? "Etapa fechada." : "Etapa reaberta. O professor já pode corrigir.",
    );
  }

  function toggleAction(value: typeof action) {
    setAction(value);
    setError(null);
    setNotice("");
  }

  const needsScheme = sheet.is_graded && !scheme;
  const failure = error ? (
    <InlineAlert tone="danger" title="Não foi possível concluir">
      {error.detail}
    </InlineAlert>
  ) : null;

  return (
    <>
      <PageHeader
        title="Notas e fechamento"
        description={[sectionTitle(section), section.unit_name, scheme?.name]
          .filter(Boolean)
          .join(" · ")}
        breadcrumbs={[
          list,
          { label: sectionTitle(section), href: base },
          { label: "Notas e fechamento" },
        ]}
        actions={
          <>
            {sheet.can_reopen ? (
              <Button variant="secondary" onClick={() => toggleAction("reopening")}>
                <LockOpen aria-hidden="true" />
                Reabrir etapa
              </Button>
            ) : null}
            {sheet.can_edit ? (
              <Button
                disabled={sheet.pending.length > 0 || changed > 0}
                onClick={() => toggleAction("closing")}
              >
                <Lock aria-hidden="true" />
                Fechar etapa
              </Button>
            ) : null}
          </>
        }
      />
      <div className="flex flex-col gap-5">
        <nav aria-label="Etapas" className="flex flex-wrap gap-2">
          {sheet.stages.map((s) => (
            <Link
              key={s.id}
              href={`${base}/notas?etapa=${s.id}`}
              aria-current={s.id === stage.id ? "page" : undefined}
              onClick={(e) => {
                if (changed === 0 || s.id === stage.id) return;
                e.preventDefault();
                setNotice("");
                setError({
                  status: 0,
                  code: "unsaved",
                  detail: "Salve ou descarte as alterações antes de trocar de etapa.",
                  fieldErrors: {},
                  retryAfterSeconds: null,
                });
              }}
              className={cn(
                "state-layer border-outline inline-flex min-h-11 items-center rounded-sm border px-4 text-sm font-medium",
                s.id === stage.id &&
                  "bg-secondary-container text-on-secondary-container border-transparent",
              )}
            >
              {s.name}
            </Link>
          ))}
          {sheet.has_final_recovery ? (
            <Link
              href={`${base}/recuperacao-final`}
              className="text-link inline-flex min-h-11 items-center px-2 text-sm font-medium underline-offset-2 hover:underline"
            >
              Recuperação final
            </Link>
          ) : null}
        </nav>
        <p className="flex flex-wrap items-center gap-2 text-sm">
          <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
          <span className="text-text-muted">
            {formatDate(stage.start_date)} a {formatDate(stage.end_date)} · lançamentos até{" "}
            {formatDate(stage.entry_deadline)}
          </span>
        </p>
        {!sheet.can_edit && sheet.locked_reason ? (
          <InlineAlert tone="info" title="Somente consulta">
            {sheet.locked_reason}
          </InlineAlert>
        ) : null}
        {sheet.pending.length > 0 ? (
          <InlineAlert tone={needsScheme ? "warning" : "info"} title="Falta para fechar a etapa">
            <ul className="list-disc pl-5">
              {sheet.pending.map((text) => (
                <li key={text}>{text}</li>
              ))}
            </ul>
          </InlineAlert>
        ) : null}

        {!sheet.is_graded ? (
          <EmptyState
            icon={ClipboardList}
            title="Disciplina sem avaliação"
            description="Para fechar a etapa, basta que todas as aulas tenham chamada."
          />
        ) : needsScheme ? null : rows.length === 0 ? (
          <EmptyState
            icon={Users}
            title="Nenhum aluno na etapa"
            description="Os alunos entram na grade quando a matrícula é efetivada."
          />
        ) : numeric ? (
          <section aria-label="Notas" className="flex flex-col gap-3">
            {sheet.can_edit ? (
              <div className="flex flex-wrap gap-2">
                <Button variant="secondary" onClick={() => setTarget("regular")}>
                  <Plus aria-hidden="true" />
                  Nova avaliação
                </Button>
                {scheme?.recovery_policy !== "none" &&
                !assessments.some((a) => a.kind === "recovery") ? (
                  <Button variant="secondary" onClick={() => setTarget("recovery")}>
                    <Plus aria-hidden="true" />
                    Recuperação
                  </Button>
                ) : null}
              </div>
            ) : null}
            {assessments.length === 0 ? (
              <EmptyState
                icon={ClipboardList}
                title="Nenhuma avaliação na etapa"
                description={
                  sheet.can_edit
                    ? "Cadastre a primeira avaliação para lançar as notas."
                    : "As notas aparecem aqui quando o professor cadastrar as avaliações."
                }
              />
            ) : (
              <>
                {sheet.can_edit ? (
                  <p className="text-text-muted text-sm">
                    Digite D para dispensar o aluno de uma avaliação. Enter vai para o próximo
                    aluno.
                  </p>
                ) : null}
                <GradeTable
                  sheet={sheet}
                  edits={scores}
                  onOpen={setTarget}
                  onEdit={(key, text) => {
                    setNotice("");
                    setScores((old) => ({ ...old, [key]: text }));
                  }}
                />
              </>
            )}
          </section>
        ) : (
          <RecordList
            sheet={sheet}
            edits={records}
            onEdit={(id, value) => {
              setNotice("");
              setRecords((old) => ({ ...old, [id]: value }));
            }}
          />
        )}

        {action === null ? failure : null}
        {notice ? <InlineAlert tone="success" title={notice} /> : null}
        {sheet.can_edit && changed > 0 ? (
          <div className="border-border bg-surface shadow-2 sticky bottom-20 z-20 flex flex-col gap-3 rounded-md border p-4 md:bottom-4">
            {sheet.needs_reason ? (
              <ReasonField id="grades-reason" value={reason} onChange={setReason} />
            ) : null}
            <div className="flex flex-wrap items-center gap-2">
              <p className="mr-auto text-sm max-sm:w-full" aria-live="polite">
                {invalid > 0
                  ? `${invalid} nota(s) inválida(s): use de 0 ao valor da avaliação, ou D.`
                  : `${changed} alteração(ões) por salvar.`}
              </p>
              <Button variant="ghost" size="lg" onClick={discard}>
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

      {target ? (
        <AssessmentDialog
          sheet={sheet}
          target={target}
          onClose={() => setTarget(null)}
          onSaved={(next) => {
            const kept = new Set(next.assessments.map((a) => a.id));
            setScores((old) =>
              Object.fromEntries(
                Object.entries(old).filter(([key]) => kept.has(key.split(":")[0]!)),
              ),
            );
            setTarget(null);
            apply(next, "Avaliações atualizadas.");
          }}
        />
      ) : null}
      <ConfirmDialog
        open={action === "closing"}
        onOpenChange={() => toggleAction(null)}
        title={`Fechar a etapa ${stage.name}?`}
        consequence={`Os resultados de ${rows.length} aluno(s)${
          below > 0 ? `, ${below} abaixo do esperado,` : ""
        } ficam congelados. Aulas, chamadas e notas da etapa não mudam mais; só a Direção reabre.`}
        confirmLabel="Fechar etapa"
        loading={pending}
        confirmDisabled={sheet.needs_reason && !reason.trim()}
        onConfirm={() => void confirm()}
      >
        {failure}
        {sheet.needs_reason ? (
          <ReasonField id="closing-reason" value={reason} onChange={setReason} />
        ) : null}
      </ConfirmDialog>
      <ConfirmDialog
        open={action === "reopening"}
        onOpenChange={() => toggleAction(null)}
        title={`Reabrir a etapa ${stage.name}?`}
        consequence="O professor volta a corrigir, mesmo depois do prazo. Ao fechar de novo, os alunos com resultado alterado e as famílias são avisados."
        confirmLabel="Reabrir etapa"
        loading={pending}
        confirmDisabled={!reason.trim()}
        onConfirm={() => void confirm()}
      >
        {failure}
        <ReasonField
          id="reopening-reason"
          label="Justificativa da reabertura"
          hint="O texto fica na auditoria."
          value={reason}
          onChange={setReason}
        />
      </ConfirmDialog>
    </>
  );
}
