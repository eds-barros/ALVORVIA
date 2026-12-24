import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { TranscriptScreen } from "@/components/academic/transcript";
import type { Transcript } from "@/lib/academic";
import { isUuid } from "@/lib/server/params";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Histórico escolar" };

/** Histórico escolar do aluno (RF-ACA-010, T-142). */
export default async function TranscriptPage({ params }: { params: Promise<{ id: string }> }) {
  const [access, { id }] = await Promise.all([getTenantAccess(), params]);
  requireModule(access, "academic");
  requirePermission(access, "academic.result.manage");
  if (!isUuid(id)) notFound();
  return (
    <TranscriptScreen
      initial={await loadOrRedirect<Transcript>(`academic/students/${id}/transcript/`)}
    />
  );
}
