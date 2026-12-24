import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { LessonScreen, BACKOFFICE_AREA } from "@/components/academic/diary";
import type { components } from "@/lib/api/schema";
import { todayIso } from "@/lib/format";
import { isUuid } from "@/lib/server/params";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Aula" };

/** Aula vista pela Coordenação; a Direção corrige com justificativa. */
export default async function LessonPage({ params }: { params: Promise<{ id: string }> }) {
  const [access, { id }] = await Promise.all([getTenantAccess(), params]);
  requireModule(access, "academic");
  requirePermission(access, "academic.diary.view");
  if (!isUuid(id)) notFound();
  const data = await loadOrRedirect<components["schemas"]["LessonDetail"]>(
    `academic/lessons/${id}/`,
  );
  return <LessonScreen detail={data} today={todayIso()} area={BACKOFFICE_AREA} />;
}
