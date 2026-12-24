import type { Metadata } from "next";

import { SchemeForm, type CurriculumOption } from "@/components/academic/scheme-form";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Novo sistema de avaliação" };

/** Cria um sistema de avaliação, com simulador (T-171). */
export default async function NewSchemePage() {
  const access = await getTenantAccess();
  requireModule(access, "academic");
  requirePermission(access, "academic.grading.manage");
  const options = await loadOrRedirect<CurriculumOption[]>("academic/grading-schemes/options/");
  return <SchemeForm options={options} />;
}
