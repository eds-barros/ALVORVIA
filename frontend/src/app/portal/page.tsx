import {
  Bell,
  CalendarDays,
  GraduationCap,
  MessageSquareWarning,
  RefreshCw,
  Wallet,
} from "lucide-react";
import type { Metadata } from "next";
import { cookies } from "next/headers";
import Link from "next/link";

import { PortalAcademicSummary } from "@/components/academic/portal-summary";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import type { components } from "@/lib/api/schema";
import { renewalSituation } from "@/lib/enrollment";
import { examDay, examTitle, nextExams, type PortalExam } from "@/lib/exams";
import { PORTAL_FINANCE, type PortalInstallment } from "@/lib/finance";
import { formatDate, formatMoney, todayIso } from "@/lib/format";
import { PORTAL_OCCURRENCES } from "@/lib/occurrences";
import {
  relationshipLabel,
  selectedStudent,
  STUDENT_COOKIE,
  type PortalContext,
} from "@/lib/portal";
import { loadPortalOccurrences } from "@/lib/server/occurrences";
import { getTenantAccess, loadOrRedirect } from "@/lib/server/session";

export const metadata: Metadata = { title: "Início" };

type InboxSummary = components["schemas"]["InboxSummary"];
type AcademicSummary = components["schemas"]["PortalAcademicSummary"];
type Renewal = components["schemas"]["PortalReEnrollment"];

/** Início do portal: aluno selecionado e avisos pendentes (RF-POR-001, RF-POR-004). */
export default async function PortalHomePage() {
  const [access, context, jar] = await Promise.all([
    getTenantAccess(),
    loadOrRedirect<PortalContext>("portal/context/"),
    cookies(),
  ]);
  const student = selectedStudent(context.students, jar.get(STUDENT_COOKIE)?.value);
  const has = (module: string) => access.modules.includes(module);
  const academic = student && has("academic") ? `academic/portal/students/${student.id}` : null;
  const [offers, summary, installments, allExams, progress, occurrences] = await Promise.all([
    has("enrollment") ? loadOrRedirect<Renewal[]>("enrollment/portal/re-enrollments/") : [],
    has("communication") ? loadOrRedirect<InboxSummary>("communication/inbox/summary/") : null,
    student?.is_payer && has("finance")
      ? loadOrRedirect<PortalInstallment[]>(`finance/portal/students/${student.id}/installments/`)
      : [],
    academic ? loadOrRedirect<PortalExam[]>(`${academic}/exams/`) : [],
    academic ? loadOrRedirect<AcademicSummary>(`${academic}/summary/`) : null,
    academic ? loadPortalOccurrences(student!.id) : null,
  ]);
  const today = todayIso();
  const renewals = offers.filter((r) => r.situation !== "confirmed");
  const next = installments.find((x) => x.status === "open");
  const toAcknowledge = (occurrences ?? []).filter((o) => o.can_acknowledge).length;
  const exams = nextExams(allExams, today);

  return (
    <>
      <PageHeader title={`Olá, ${context.display_name}`} />
      <div className="flex flex-col gap-4">
        {toAcknowledge > 0 ? (
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <MessageSquareWarning aria-hidden="true" className="size-5" />
                {toAcknowledge === 1
                  ? "Uma ocorrência pede sua ciência"
                  : `${toAcknowledge} ocorrências pedem sua ciência`}
              </CardTitle>
              <CardDescription>A escola comunicou algo sobre {student!.name}.</CardDescription>
            </CardHeader>
            <CardContent>
              <Link
                href={PORTAL_OCCURRENCES}
                className="text-link text-sm font-medium underline-offset-4 hover:underline"
              >
                Ler e dar ciência
              </Link>
            </CardContent>
          </Card>
        ) : null}
        {renewals.length > 0 ? (
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <RefreshCw aria-hidden="true" className="size-5" />
                Rematrícula
              </CardTitle>
              <CardDescription>
                {renewals
                  .map((r) => `${r.student_name}: ${renewalSituation(r.situation).label}`)
                  .join(" · ")}
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Link
                href="/portal/rematricula"
                className="text-link text-sm font-medium underline-offset-4 hover:underline"
              >
                Ver rematrícula
              </Link>
            </CardContent>
          </Card>
        ) : null}
        {student ? (
          <Card>
            <CardHeader>
              <CardTitle>{student.name}</CardTitle>
              <CardDescription>
                {relationshipLabel(student.relationship)} · RA {student.registration_number} ·{" "}
                {student.unit_name}
              </CardDescription>
            </CardHeader>
            <CardContent className="text-text-muted flex flex-col gap-4 text-sm">
              {progress?.current ? <PortalAcademicSummary current={progress.current} /> : null}
              {academic ? (
                <Link
                  href="/portal/academico"
                  className="text-link font-medium underline-offset-4 hover:underline"
                >
                  Ver provas, notas e frequência
                </Link>
              ) : (
                "Notas e frequência aparecem aqui quando os módulos forem liberados pela instituição."
              )}
            </CardContent>
          </Card>
        ) : (
          <EmptyState
            icon={GraduationCap}
            title="Nenhum aluno vinculado"
            description="Procure a secretaria da instituição para vincular seu cadastro ao aluno."
          />
        )}
        {exams[0] ? (
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <CalendarDays aria-hidden="true" className="size-5" />
                {exams.length > 1 ? "Próximas provas" : "Próxima prova"}
              </CardTitle>
              <CardDescription>
                {examDay(exams[0].date, today)}: {exams.map(examTitle).join("; ")}
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Link
                href="/portal/academico"
                className="text-link text-sm font-medium underline-offset-4 hover:underline"
              >
                Ver calendário de provas
              </Link>
            </CardContent>
          </Card>
        ) : null}
        {next ? (
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Wallet aria-hidden="true" className="size-5" />
                {next.is_overdue ? "Parcela vencida" : "Próxima parcela"}
              </CardTitle>
              <CardDescription>
                {formatMoney(next.due_today)} · {next.is_overdue ? "venceu" : "vence"} em{" "}
                {formatDate(next.due_date)}
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Link
                href={`${PORTAL_FINANCE}/${next.id}`}
                className="text-link text-sm font-medium underline-offset-4 hover:underline"
              >
                Pagar com PIX ou boleto
              </Link>
            </CardContent>
          </Card>
        ) : null}
        {summary ? (
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Bell aria-hidden="true" className="size-5" />
                Avisos
              </CardTitle>
              <CardDescription>
                {summary.unread === 0 && summary.pending_ack === 0
                  ? "Nenhum aviso pendente."
                  : `${summary.unread} não lido(s) · ${summary.pending_ack} aguardando confirmação`}
              </CardDescription>
            </CardHeader>
            <CardContent>
              <Link
                href="/portal/avisos"
                className="text-link text-sm font-medium underline-offset-4 hover:underline"
              >
                Ver avisos
              </Link>
            </CardContent>
          </Card>
        ) : null}
      </div>
    </>
  );
}
