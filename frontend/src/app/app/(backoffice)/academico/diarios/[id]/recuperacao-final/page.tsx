import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { BACKOFFICE_AREA } from "@/components/academic/diary";
import { ExamSheetScreen } from "@/components/academic/exam-sheet";
import type { ExamSheet } from "@/lib/academic";
import { isUuid } from "@/lib/server/params";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Recuperação final" };

/** Recuperação final ou exame da turma-disciplina (RF-ACA-006). */
export default async function FinalRecoveryPage({ params }: { params: Promise<{ id: string }> }) {
  const [access, { id }] = await Promise.all([getTenantAccess(), params]);
  requireModule(access, "academic");
  requirePermission(access, "academic.diary.view");
  if (!isUuid(id)) notFound();
  const data = await loadOrRedirect<ExamSheet>(`academic/sections/${id}/final-recovery/`);
  return (
    <ExamSheetScreen
      initial={data}
      base={`${BACKOFFICE_AREA.sections}/${id}`}
      list={BACKOFFICE_AREA.list}
    />
  );
}
