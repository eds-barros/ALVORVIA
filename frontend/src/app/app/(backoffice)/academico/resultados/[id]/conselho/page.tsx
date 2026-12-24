import type { Metadata } from "next";
import { notFound, redirect } from "next/navigation";

import { CouncilForm } from "@/components/academic/council-form";
import { RESULTS_LIST, type ClassResult } from "@/lib/academic";
import { todayIso } from "@/lib/format";
import { isUuid } from "@/lib/server/params";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Conselho de classe" };

/** Registro do conselho de classe (T-141). Só com o resultado apurado e ainda não publicado. */
export default async function CouncilPage({ params }: { params: Promise<{ id: string }> }) {
  const [access, { id }] = await Promise.all([getTenantAccess(), params]);
  requireModule(access, "academic");
  requirePermission(access, "academic.council.manage");
  if (!isUuid(id)) notFound();
  const data = await loadOrRedirect<ClassResult>(`academic/results/${id}/`);
  if (data.status !== "computed") redirect(`${RESULTS_LIST}/${id}`);
  return <CouncilForm data={data} today={todayIso()} />;
}
