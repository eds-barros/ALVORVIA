import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { BACKOFFICE_AREA } from "@/components/academic/diary";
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

/** Notas vistas pela Coordenação; a Direção corrige e reabre com justificativa. */
export default async function GradesPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<SearchParams>;
}) {
  const [access, { id }, query] = await Promise.all([getTenantAccess(), params, searchParams]);
  requireModule(access, "academic");
  requirePermission(access, "academic.diary.view");
  const stage_id = param(query, "etapa", 40);
  if (!isUuid(id) || (stage_id && !isUuid(stage_id))) notFound();
  const data = await loadOrRedirect<GradeSheet>(
    `academic/sections/${id}/grades/${queryString({ stage_id })}`,
  );
  return (
    <GradesScreen
      key={data.stage.id}
      initial={data}
      base={`${BACKOFFICE_AREA.sections}/${id}`}
      list={BACKOFFICE_AREA.list}
    />
  );
}
