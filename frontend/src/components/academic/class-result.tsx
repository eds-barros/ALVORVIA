"use client";

import { Calculator, FileText, Gavel, LockOpen, Send, Users } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { DownloadButton } from "@/components/academic/download-button";
import { ReasonField } from "@/components/academic/reason-field";
import { ExportButtons } from "@/components/reports/export-buttons";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import {
  formatFinal,
  formatHours,
  formatPct,
  outcomeStatus,
  RESULTS_LIST,
  resultStatus,
  type ClassResult,
  type StudentResult,
} from "@/lib/academic";
import type { components } from "@/lib/api/schema";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { formatDateTime } from "@/lib/format";
import { browserDownloadUrl } from "@/lib/people";

type Action = "compute" | "publish" | "reopen";
type Subject = StudentResult["subjects"][number];

const DONE: Record<Action, string> = {
  compute: "Resultado apurado.",
  publish: "Resultado publicado. As famílias foram avisadas.",
  reopen: "Resultado reaberto.",
};
const UNDEFINED: readonly string[] = ["in_recovery", "missing"];

/** "Média 4,5 · recuperação 6,0 · nota final 6,0". */
function subjectDetail(s: Subject, stages: number): string {
  if (s.concept) return `Conceito ${s.concept}`;
  if (s.year_average === null) return s.status === "missing" ? "Sem notas" : "Sem nota";
  const parts = [`Média ${formatFinal(s.year_average)}`];
  if (s.exam_score !== null) {
    parts.push(
      `recuperação ${formatFinal(s.exam_score)}`,
      `nota final ${formatFinal(s.final_average)}`,
    );
  }
  if (s.stages_count < stages) parts.push(`${s.stages_count} de ${stages} etapas`);
  return parts.join(" · ");
}

/** Resultado final da turma: apurar, passar pelo conselho e publicar (HU-ACA-004, T-142). */
export function ClassResultScreen({
  initial,
  canExport = false,
}: {
  initial: ClassResult;
  /** Pode exportar a ata de resultados finais. */
  canExport?: boolean;
}) {
  const { run, pending, error, setError } = useAction();
  const [data, setData] = useState(initial);
  const [action, setAction] = useState<Exclude<Action, "compute"> | null>(null);
  const [reason, setReason] = useState("");
  const [notice, setNotice] = useState("");
  const [stage, setStage] = useState("");

  const base = `academic/results/${data.class_group_id}`;
  const status = resultStatus(data.status);
  const blocked = data.students.filter((s) => UNDEFINED.includes(s.status)).length;
  const isPublished = data.status === "published";

  async function send(what: Action) {
    setNotice("");
    const result = await run(
      () => bff<ClassResult>("POST", `${base}/${what}`, what === "reopen" ? { reason } : undefined),
      { refresh: false },
    );
    if (!result.ok) return;
    setData(result.data);
    setAction(null);
    setReason("");
    setNotice(DONE[what]);
  }

  async function openMinutes() {
    const result = await run(
      () => bff<components["schemas"]["AcademicDownload"]>("GET", `${base}/council/document`),
      { refresh: false },
    );
    if (result.ok) window.open(browserDownloadUrl(result.data.url), "_blank", "noopener");
  }

  function toggle(value: typeof action) {
    setAction(value);
    setError(null);
    setNotice("");
  }

  const failure = error ? (
    <InlineAlert tone="danger" title="Não foi possível concluir">
      {error.detail}
    </InlineAlert>
  ) : null;

  return (
    <>
      <PageHeader
        title={`Resultado final · ${data.class_group_name}`}
        description={`${data.level_name} · ${data.period_name}`}
        breadcrumbs={[
          { label: "Diários", href: "/app/academico" },
          { label: "Resultado final", href: RESULTS_LIST },
          { label: data.class_group_name },
        ]}
        actions={
          <>
            {data.can_reopen ? (
              <Button variant="secondary" onClick={() => toggle("reopen")}>
                <LockOpen aria-hidden="true" />
                Reabrir resultado
              </Button>
            ) : null}
            {data.can_manage && !isPublished ? (
              <Button
                variant={data.status === "open" ? "primary" : "secondary"}
                disabled={data.pending.length > 0}
                loading={pending && action === null}
                onClick={() => void send("compute")}
              >
                <Calculator aria-hidden="true" />
                {data.status === "open" ? "Apurar resultado" : "Apurar de novo"}
              </Button>
            ) : null}
            {data.can_council && data.status === "computed" ? (
              <Button asChild variant="secondary">
                <Link href={`${RESULTS_LIST}/${data.class_group_id}/conselho`}>
                  <Gavel aria-hidden="true" />
                  Conselho de classe
                </Link>
              </Button>
            ) : null}
            {data.can_manage && data.status === "computed" ? (
              <Button
                disabled={blocked > 0 || data.pending.length > 0}
                onClick={() => toggle("publish")}
              >
                <Send aria-hidden="true" />
                Publicar
              </Button>
            ) : null}
          </>
        }
      />
      <div className="flex flex-col gap-5">
        <p className="flex flex-wrap items-center gap-2 text-sm">
          <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
          <span className="text-text-muted">
            {isPublished && data.published_at
              ? `Publicado em ${formatDateTime(data.published_at)}`
              : data.computed_at
                ? `Última apuração em ${formatDateTime(data.computed_at)}`
                : "A apuração segue a ordem: frequência, nota, recuperação final e conselho."}
          </span>
          {data.council?.has_document ? (
            <Button variant="ghost" size="sm" onClick={() => void openMinutes()}>
              <FileText aria-hidden="true" />
              Ata do conselho
            </Button>
          ) : null}
        </p>
        {action === null ? failure : null}
        {notice ? <InlineAlert tone="success" title={notice} /> : null}
        {data.pending.length > 0 ? (
          <InlineAlert tone="info" title="Falta para apurar o resultado">
            <ul className="list-disc pl-5">
              {data.pending.map((text) => (
                <li key={text}>{text}</li>
              ))}
            </ul>
          </InlineAlert>
        ) : null}
        {data.status === "computed" && blocked > 0 ? (
          <InlineAlert tone="warning" title={`${blocked} aluno(s) sem situação definida`}>
            Lance a recuperação final no diário da disciplina. Quem não tem notas suficientes
            depende do conselho de classe.
          </InlineAlert>
        ) : null}

        {canExport && data.students.length > 0 ? (
          <div className="flex flex-wrap items-center gap-3">
            <span className="text-sm font-medium">Ata de resultados finais</span>
            <ExportButtons
              path={`academic/reports/classes/${data.class_group_id}/grades`}
              report={`Ata de resultados finais ${data.class_group_name}`}
            />
          </div>
        ) : null}

        {data.can_manage ? (
          <section
            aria-label="Boletins"
            className="border-border bg-surface flex flex-wrap items-end gap-3 rounded-md border p-4"
          >
            <label className="flex flex-col gap-1 text-sm sm:w-56">
              <span className="font-medium">Boletim</span>
              <Select value={stage} onChange={(e) => setStage(e.target.value)}>
                <option value="">Ano inteiro</option>
                {data.stages.map((s) => (
                  <option key={s.id} value={s.id}>
                    {`Até ${s.name}`}
                  </option>
                ))}
              </Select>
            </label>
            <DownloadButton
              path={`${base}/report-cards${stage ? `?stage_id=${stage}` : ""}`}
              filename={`boletins-${data.class_group_name}.pdf`}
            >
              Baixar boletins da turma
            </DownloadButton>
          </section>
        ) : null}

        {data.students.length === 0 ? (
          <EmptyState
            icon={Users}
            title="Resultado ainda não apurado"
            description="Depois da apuração, a situação de cada aluno aparece aqui."
          />
        ) : (
          <Table caption="Resultado por aluno">
            <THead>
              <tr>
                <Th>Aluno</Th>
                <Th>Situação</Th>
                <Th>Frequência</Th>
                <Th>Disciplinas</Th>
                {data.can_manage ? <Th>Documentos</Th> : null}
              </tr>
            </THead>
            <TBody>
              {data.students.map((s) => {
                const outcome = outcomeStatus(s.status);
                return (
                  <tr key={s.enrollment_id}>
                    <Td>
                      <span className="font-medium">{s.student_name}</span>
                      <span className="text-text-muted block text-xs">
                        RA {s.registration_number}
                      </span>
                    </Td>
                    <Td>
                      <StatusBadge tone={outcome.tone}>{outcome.label}</StatusBadge>
                      {s.status === "approved_by_council" ? (
                        <span className="text-text-muted block text-xs">
                          Apurado: {outcomeStatus(s.base_status).label.toLowerCase()}
                        </span>
                      ) : null}
                    </Td>
                    <Td>
                      {formatPct(s.attendance_pct)}
                      <span className="text-text-muted block text-xs">
                        mínimo {formatPct(s.min_attendance_pct)} · {formatHours(s.absent_hours)}{" "}
                        falta(s)
                      </span>
                    </Td>
                    <Td>
                      <ul className="flex flex-col gap-1">
                        {s.subjects.map((x) => {
                          const st = outcomeStatus(x.status);
                          const good = st.tone === "success";
                          return (
                            <li key={x.subject_name}>
                              <span className="font-medium">{x.subject_name}</span>
                              <span className="text-text-muted">
                                {" "}
                                · {subjectDetail(x, data.stages.length)}
                              </span>
                              {good ? null : (
                                <span
                                  className={st.tone === "danger" ? "text-danger" : "text-warning"}
                                >
                                  {" "}
                                  · {st.label.toLowerCase()}
                                </span>
                              )}
                            </li>
                          );
                        })}
                      </ul>
                    </Td>
                    {data.can_manage ? (
                      <Td>
                        <span className="flex flex-col items-start gap-1">
                          <DownloadButton
                            variant="ghost"
                            size="sm"
                            path={`academic/enrollments/${s.enrollment_id}/report-card${
                              stage ? `?stage_id=${stage}` : ""
                            }`}
                            filename={`boletim-${s.registration_number}.pdf`}
                            aria-label={`Boletim de ${s.student_name}`}
                          >
                            Boletim
                          </DownloadButton>
                          <Button asChild variant="ghost" size="sm">
                            <Link
                              href={`/app/academico/historico/${s.student_id}`}
                              aria-label={`Histórico escolar de ${s.student_name}`}
                            >
                              <FileText aria-hidden="true" />
                              Histórico
                            </Link>
                          </Button>
                        </span>
                      </Td>
                    ) : null}
                  </tr>
                );
              })}
            </TBody>
          </Table>
        )}
      </div>
      <ConfirmDialog
        open={action === "publish"}
        onOpenChange={() => toggle(null)}
        title="Publicar o resultado final?"
        consequence={`A situação de ${data.students.length} aluno(s) aparece no portal, e as famílias são avisadas. Depois disso, só a Direção reabre, com justificativa.`}
        confirmLabel="Publicar"
        loading={pending}
        onConfirm={() => void send("publish")}
      >
        {failure}
      </ConfirmDialog>
      <ConfirmDialog
        open={action === "reopen"}
        onOpenChange={() => toggle(null)}
        title="Reabrir o resultado final?"
        consequence="O resultado sai do portal até ser publicado de novo. Só quem tiver a situação alterada é avisado outra vez."
        confirmLabel="Reabrir resultado"
        loading={pending}
        confirmDisabled={!reason.trim()}
        onConfirm={() => void send("reopen")}
      >
        {failure}
        <ReasonField
          id="reopen-reason"
          label="Justificativa da reabertura"
          hint="O texto fica na auditoria."
          value={reason}
          onChange={setReason}
        />
      </ConfirmDialog>
    </>
  );
}
