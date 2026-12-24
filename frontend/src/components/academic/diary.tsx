import { BookOpen, ChevronRight, ClipboardList, Users } from "lucide-react";
import Link from "next/link";

import { AttendanceSheet } from "@/components/academic/attendance-sheet";
import { DeleteLessonDialog, LessonDialog } from "@/components/academic/lesson-dialog";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { InlineAlert } from "@/components/ui/inline-alert";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  formatHours,
  formatPct,
  lessonStatus,
  sectionTitle,
  type DiarySection,
  type Lesson,
} from "@/lib/academic";
import type { components } from "@/lib/api/schema";
import { formatDate } from "@/lib/format";

type S = components["schemas"];

/** Rotas da área que mostra o diário: professor ou Coordenação. */
export interface DiaryArea {
  sections: string;
  lessons: string;
  /** Tela que lista os diários. */
  list: { label: string; href: string };
}

export const TEACHER_AREA: DiaryArea = {
  sections: "/app/professor/turmas",
  lessons: "/app/professor/aulas",
  list: { label: "Minhas turmas", href: "/app/professor/turmas" },
};

export const BACKOFFICE_AREA: DiaryArea = {
  sections: "/app/academico/diarios",
  lessons: "/app/academico/aulas",
  list: { label: "Diários", href: "/app/academico" },
};

/** Aulas em lista, com a situação da chamada. */
export function LessonList({
  lessons,
  today,
  area,
  sections,
  label,
}: {
  lessons: Lesson[];
  today: string;
  area: DiaryArea;
  /** Quando a lista mistura turmas, identifica cada aula. */
  sections?: DiarySection[];
  label: string;
}) {
  return (
    <ul
      aria-label={label}
      className="border-border bg-surface divide-border divide-y rounded-md border"
    >
      {lessons.map((l) => {
        const st = lessonStatus(l, today);
        const section = sections?.find((s) => s.id === l.section_id);
        return (
          <li key={l.id}>
            <Link
              href={`${area.lessons}/${l.id}`}
              className="hover:bg-surface-muted flex min-h-14 items-center justify-between gap-3 px-4 py-2"
            >
              <span className="min-w-0">
                <span className="block font-medium">
                  {section ? `${sectionTitle(section)} · ` : ""}
                  {formatDate(l.date)}
                </span>
                <span className="text-text-muted block truncate text-sm">
                  {l.content || l.plan || "Conteúdo não registrado"}
                </span>
              </span>
              <span className="flex shrink-0 items-center gap-2">
                {l.attendance_taken_at && l.absent_total > 0 ? (
                  <span className="text-text-muted text-sm">{l.absent_total} falta(s)</span>
                ) : null}
                <StatusBadge tone={st.tone}>{st.label}</StatusBadge>
                <ChevronRight aria-hidden="true" className="text-text-muted size-4" />
              </span>
            </Link>
          </li>
        );
      })}
    </ul>
  );
}

/** Cartões das turmas-disciplina do professor. */
export function SectionCards({ sections, today }: { sections: DiarySection[]; today: string }) {
  return (
    <ul aria-label="Turmas" className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
      {sections.map((s) => (
        <li key={s.id}>
          <Card className="h-full">
            <CardHeader>
              <CardTitle>
                <Link
                  href={`${TEACHER_AREA.sections}/${s.id}`}
                  className="underline-offset-4 hover:underline"
                >
                  {sectionTitle(s)}
                </Link>
              </CardTitle>
              <p className="text-text-muted text-sm">
                {s.shift_label} · {s.unit_name} · {s.period_name}
              </p>
            </CardHeader>
            <CardContent className="flex flex-col gap-3">
              <p className="text-sm">
                {s.students_total} aluno(s) · {s.lessons_total} aula(s)
              </p>
              {s.lessons_pending > 0 ? (
                <StatusBadge tone="warning" className="self-start">
                  {`${s.lessons_pending} sem chamada`}
                </StatusBadge>
              ) : null}
              <div className="flex flex-wrap gap-2">
                <LessonDialog
                  sectionId={s.id}
                  lessonBase={TEACHER_AREA.lessons}
                  today={today}
                  size="lg"
                />
                <Button asChild size="lg" variant="secondary">
                  <Link
                    href={`${TEACHER_AREA.sections}/${s.id}/notas`}
                    aria-label={`Notas de ${sectionTitle(s)}`}
                  >
                    Notas
                  </Link>
                </Button>
              </div>
            </CardContent>
          </Card>
        </li>
      ))}
    </ul>
  );
}

/** Diário da turma-disciplina: aulas e frequência por aluno (T-303). */
export function DiaryScreen({
  diary,
  today,
  area,
}: {
  diary: S["Diary"];
  today: string;
  area: DiaryArea;
}) {
  const { section } = diary;
  const stage = diary.stages.find((s) => s.start_date <= today && today <= s.end_date);
  return (
    <>
      <PageHeader
        title={sectionTitle(section)}
        description={[
          section.unit_name,
          section.period_name,
          section.teacher_names.join(", ") || "Sem professor alocado",
        ].join(" · ")}
        breadcrumbs={[area.list, { label: sectionTitle(section) }]}
        actions={
          <>
            <Button asChild variant="secondary">
              <Link href={`${area.sections}/${section.id}/notas`}>
                <ClipboardList aria-hidden="true" />
                Notas e fechamento
              </Link>
            </Button>
            {diary.can_edit || diary.can_override ? (
              <LessonDialog
                sectionId={section.id}
                lessonBase={area.lessons}
                today={today}
                asksReason={!diary.can_edit}
              />
            ) : null}
          </>
        }
      />
      {stage ? (
        <p className="text-text-muted mb-4 text-sm">
          {stage.name}: lançamentos até {formatDate(stage.entry_deadline)}.
        </p>
      ) : null}
      <Tabs defaultValue="lessons">
        <TabsList aria-label="Diário">
          <TabsTrigger value="lessons">Aulas</TabsTrigger>
          <TabsTrigger value="students">Frequência</TabsTrigger>
        </TabsList>
        <TabsContent value="lessons">
          {diary.lessons.length === 0 ? (
            <EmptyState
              icon={BookOpen}
              title="Nenhuma aula registrada"
              description="Registre a primeira aula para abrir a chamada."
            />
          ) : (
            <LessonList lessons={diary.lessons} today={today} area={area} label="Aulas" />
          )}
        </TabsContent>
        <TabsContent value="students">
          {diary.students.length === 0 ? (
            <EmptyState
              icon={Users}
              title="Nenhum aluno na turma"
              description="Os alunos entram no diário quando a matrícula é efetivada."
            />
          ) : (
            <Table caption="Frequência dos alunos">
              <THead>
                <tr>
                  <Th>Aluno</Th>
                  <Th>Faltas (horas-aula)</Th>
                  <Th>Justificadas</Th>
                  <Th>Horas-aula dadas</Th>
                  <Th>Presença</Th>
                </tr>
              </THead>
              <TBody>
                {diary.students.map((s) => (
                  <tr key={s.section_enrollment_id}>
                    <Td>
                      <span className="font-medium">{s.student_name}</span>
                      <span className="text-text-muted block text-xs">
                        RA {s.registration_number}
                        {s.is_current ? "" : " · saiu da turma"}
                      </span>
                    </Td>
                    <Td>{formatHours(s.absent_hours)}</Td>
                    <Td>{formatHours(s.justified_hours)}</Td>
                    <Td>{formatHours(s.given_hours)}</Td>
                    <Td>{formatPct(s.attendance_pct)}</Td>
                  </tr>
                ))}
              </TBody>
            </Table>
          )}
        </TabsContent>
      </Tabs>
    </>
  );
}

/** Aula: conteúdo e chamada (T-302). */
export function LessonScreen({
  detail,
  today,
  area,
}: {
  detail: S["LessonDetail"];
  today: string;
  area: DiaryArea;
}) {
  const { lesson, section } = detail;
  const st = lessonStatus(lesson, today);
  const isFuture = lesson.date > today;
  const isTaken = Boolean(lesson.attendance_taken_at);
  const back = `${area.sections}/${section.id}`;
  return (
    <>
      <PageHeader
        title={`Aula de ${formatDate(lesson.date)}`}
        description={`${sectionTitle(section)} · ${formatHours(lesson.class_hours)} hora(s)-aula`}
        breadcrumbs={[
          area.list,
          { label: sectionTitle(section), href: back },
          { label: formatDate(lesson.date) },
        ]}
        actions={
          detail.can_edit ? (
            <>
              <LessonDialog
                sectionId={section.id}
                lessonBase={area.lessons}
                today={today}
                lesson={lesson}
                asksReason={detail.needs_reason}
              />
              {!isTaken || detail.needs_reason ? (
                <DeleteLessonDialog
                  lessonId={lesson.id}
                  backHref={back}
                  asksReason={detail.needs_reason}
                />
              ) : null}
            </>
          ) : null
        }
      />
      <div className="flex flex-col gap-6">
        <div>
          <StatusBadge tone={st.tone}>{st.label}</StatusBadge>
        </div>
        {!detail.can_edit && detail.locked_reason ? (
          <InlineAlert tone="info" title="Somente consulta">
            {detail.locked_reason}
          </InlineAlert>
        ) : null}
        <section aria-label="Conteúdo" className="grid gap-4 sm:grid-cols-2">
          {[
            ["Plano de aula", lesson.plan],
            ["Conteúdo dado", lesson.content],
          ].map(([title, text]) => (
            <div key={title}>
              <h2 className="text-text-muted text-sm font-medium">{title}</h2>
              <p className="text-sm whitespace-pre-line">{text || "Não registrado"}</p>
            </div>
          ))}
        </section>
        <section aria-labelledby="attendance-title" className="flex flex-col gap-3">
          <h2 id="attendance-title" className="text-lg font-semibold">
            Chamada
          </h2>
          {isFuture ? (
            <InlineAlert tone="info" title="Aula planejada">
              A chamada abre no dia da aula.
            </InlineAlert>
          ) : detail.roster.length === 0 ? (
            <EmptyState
              icon={Users}
              title="Nenhum aluno nesta data"
              description="Não havia alunos na turma no dia da aula."
            />
          ) : (
            <AttendanceSheet
              lessonId={lesson.id}
              roster={detail.roster}
              isTaken={isTaken}
              canEdit={detail.can_edit}
              needsReason={detail.needs_reason}
            />
          )}
        </section>
      </div>
    </>
  );
}
