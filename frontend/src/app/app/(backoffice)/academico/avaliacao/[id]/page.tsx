import type { Metadata } from "next";
import { notFound } from "next/navigation";

import {
  SchemeForm,
  type CurriculumOption,
  type SavedScheme,
} from "@/components/academic/scheme-form";
import { isUuid } from "@/lib/server/params";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Sistema de avaliação" };

/** Altera um sistema de avaliação; em uso, só o nome, a situação e as séries mudam. */
export default async function SchemePage({ params }: { params: Promise<{ id: string }> }) {
  const [access, { id }] = await Promise.all([getTenantAccess(), params]);
  requireModule(access, "academic");
  requirePermission(access, "academic.grading.manage");
  if (!isUuid(id)) notFound();
  const [scheme, options] = await Promise.all([
    loadOrRedirect<SavedScheme>(`academic/grading-schemes/${id}/`),
    loadOrRedirect<CurriculumOption[]>("academic/grading-schemes/options/"),
  ]);
  return <SchemeForm scheme={scheme} options={options} />;
}
