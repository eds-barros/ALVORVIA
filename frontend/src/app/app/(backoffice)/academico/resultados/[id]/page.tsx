import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { ClassResultScreen } from "@/components/academic/class-result";
import type { ClassResult } from "@/lib/academic";
import { canExport } from "@/lib/reports";
import { isUuid } from "@/lib/server/params";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Resultado final" };

/** Resultado final da turma (HU-ACA-004, T-142). */
export default async function ClassResultPage({ params }: { params: Promise<{ id: string }> }) {
  const [access, { id }] = await Promise.all([getTenantAccess(), params]);
  requireModule(access, "academic");
  requirePermission(access, "academic.diary.view");
  if (!isUuid(id)) notFound();
  const data = await loadOrRedirect<ClassResult>(`academic/results/${id}/`);
  // Nova apuração ou conselho: a tela recomeça com os dados do servidor.
  return (
    <ClassResultScreen
      key={JSON.stringify(data)}
      initial={data}
      canExport={canExport(access, "classes")}
    />
  );
}
