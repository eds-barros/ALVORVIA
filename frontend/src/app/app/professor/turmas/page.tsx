import { BookOpen } from "lucide-react";
import type { Metadata } from "next";

import { SectionCards } from "@/components/academic/diary";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import type { DiarySection } from "@/lib/academic";
import { todayIso } from "@/lib/format";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Minhas turmas" };

/** Turmas-disciplina em que o professor está ou esteve alocado, em períodos abertos (RN-ACA-006). */
export default async function TeacherSectionsPage() {
  const access = await getTenantAccess();
  requireModule(access, "academic");
  requirePermission(access, "academic.diary.edit");
  const sections = await loadOrRedirect<DiarySection[]>("academic/my-sections/");
  return (
    <>
      <PageHeader title="Minhas turmas" description="Diários das turmas em que você leciona." />
      {sections.length === 0 ? (
        <EmptyState
          icon={BookOpen}
          title="Nenhuma turma atribuída"
          description="A Secretaria aloca os professores nas turmas. Se falta alguma, fale com ela."
        />
      ) : (
        <SectionCards sections={sections} today={todayIso()} />
      )}
    </>
  );
}
