import "server-only";

import { headers } from "next/headers";

import { INTERNAL_HEADERS } from "@/lib/internal-headers";

export interface PageRequestContext {
  nonce: string | undefined;
  requestId: string | undefined;
  tenantSlug: string | null;
  hostKind: "tenant" | "console" | "unknown";
}

/** Contexto preenchido pelo `proxy.ts` para os componentes de servidor. */
export async function getPageRequestContext(): Promise<PageRequestContext> {
  const h = await headers();
  const kind = h.get(INTERNAL_HEADERS.area);
  return {
    nonce: h.get(INTERNAL_HEADERS.nonce) ?? undefined,
    requestId: h.get(INTERNAL_HEADERS.requestId) ?? undefined,
    tenantSlug: h.get(INTERNAL_HEADERS.tenant),
    hostKind: kind === "tenant" || kind === "console" ? kind : "unknown",
  };
}
