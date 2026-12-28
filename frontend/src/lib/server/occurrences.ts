import "server-only";

import type { PortalOccurrence } from "@/lib/occurrences";
import { serverApiGet } from "@/lib/server/api";
import { loadOrRedirect } from "@/lib/server/session";

/**
 * Ocorrências do aluno no portal. `null` quando a pessoa não responde por ele: só o responsável
 * legal do menor ou o aluno maior de idade lê as ocorrências (ADR-0054).
 */
export async function loadPortalOccurrences(studentId: string): Promise<PortalOccurrence[] | null> {
  const path = `pedagogical/portal/students/${studentId}/occurrences/`;
  const result = await serverApiGet<PortalOccurrence[]>(path);
  if (result.ok) return result.data;
  return result.status === 404 ? null : loadOrRedirect<PortalOccurrence[]>(path);
}
