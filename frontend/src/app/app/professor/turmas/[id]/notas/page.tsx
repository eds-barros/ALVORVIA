import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { TEACHER_AREA } from "@/components/academic/diary";
import { GradesScreen } from "@/components/academic/grades";
import type { GradeSheet } from "@/lib/academic";
import { isUuid, param, queryString, type SearchParams } from "@/lib/server/params";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Notas e fechamento" };

/** Notas e fechamento da etapa pelo professor (T-304, T-305). */
export default async function TeacherGradesPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<SearchParams>;
}) {
  const [access, { id }, query] = await Promise.all([getTenantAccess(), params, searchParams]);
  requireModule(access, "academic");
  requirePermission(access, "academic.diary.edit");
  const stage_id = param(query, "etapa", 40);
  if (!isUuid(id) || (stage_id && !isUuid(stage_id))) notFound();
  const data = await loadOrRedirect<GradeSheet>(
    `academic/sections/${id}/grades/${queryString({ stage_id })}`,
  );
  return (
    <GradesScreen
      key={data.stage.id}
      initial={data}
      base={`${TEACHER_AREA.sections}/${id}`}
      list={TEACHER_AREA.list}
    />
  );
}
