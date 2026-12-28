import { CalendarClock } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";

import { PageHeader } from "@/components/layout/page-header";
import { NewTimetableButton, TimetableEditor } from "@/components/scheduling/timetable-editor";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { isUuid, param, type SearchParams } from "@/lib/server/params";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";
import {
  pickVersion,
  TIMETABLES,
  versionLabel,
  type TimetableClassDetail,
  type TimetableDetail,
} from "@/lib/timetable";
import { cn } from "@/lib/utils";

export const metadata: Metadata = { title: "Quadro da turma" };

/** Quadro de uma turma: rascunho, versão em vigor e versões anteriores. */
export default async function ClassTimetablePage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<SearchParams>;
}) {
  const [access, { id }, query] = await Promise.all([getTenantAccess(), params, searchParams]);
  requireModule(access, "academic");
  requirePermission(access, "scheduling.timetable.view");
  if (!isUuid(id)) notFound();
  const detail = await loadOrRedirect<TimetableClassDetail>(`scheduling/classes/${id}/`);
  const version = pickVersion(detail.versions, param(query, "versao", 40));
  const timetable = version
    ? await loadOrRedirect<TimetableDetail>(`scheduling/timetables/${version.id}/`)
    : null;
  const hasDraft = detail.versions.some((v) => v.status === "draft");
  const canStart = detail.can_manage && !hasDraft && detail.bell_schedules.length > 0;

  return (
    <>
      <PageHeader
        title={detail.name}
        description={[detail.period_name, detail.shift_label, detail.unit_name].join(", ")}
        breadcrumbs={[{ label: "Quadro de horários", href: TIMETABLES }, { label: detail.name }]}
        actions={canStart ? <NewTimetableButton detail={detail} /> : undefined}
      />
      {detail.versions.length > 1 ? (
        <nav aria-label="Versões do quadro" className="mb-4 flex flex-wrap gap-2">
          {detail.versions.map((v) => (
            <Link
              key={v.id}
              href={`${TIMETABLES}/${id}?versao=${v.id}`}
              aria-current={v.id === version?.id ? "page" : undefined}
              className={cn(
                "border-outline state-layer rounded-full border px-4 py-1.5 text-sm",
                v.id === version?.id && "bg-brand text-brand-foreground border-transparent",
              )}
            >
              {versionLabel(v)}
            </Link>
          ))}
        </nav>
      ) : version ? (
        <p className="mb-4 text-sm font-medium">{versionLabel(version)}</p>
      ) : null}
      {timetable ? (
        <TimetableEditor key={timetable.id} timetable={timetable} detail={detail} />
      ) : (
        <EmptyState
          icon={CalendarClock}
          title="Esta turma ainda não tem quadro"
          description={
            detail.bell_schedules.length === 0
              ? "Antes de montar, cadastre o início e o fim das aulas da unidade."
              : detail.can_manage
                ? "Monte o quadro escolhendo a disciplina de cada horário. Ele só aparece para os outros depois de publicado."
                : "A Secretaria ou a Direção monta o quadro."
          }
          action={
            detail.bell_schedules.length === 0 && detail.can_manage ? (
              <Button asChild>
                <Link href={`${TIMETABLES}/configuracao`}>Cadastrar horários de aula</Link>
              </Button>
            ) : undefined
          }
        />
      )}
    </>
  );
}
