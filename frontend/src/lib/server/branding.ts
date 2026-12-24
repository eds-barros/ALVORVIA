import "server-only";

import { cache } from "react";

import type { components } from "@/lib/api/schema";
import { callApi } from "@/lib/auth/api";
import { getServerConfig } from "@/lib/config";
import { ensureRequestId } from "@/lib/request-id";
import { getPageRequestContext } from "@/lib/server/request-context";

/**
 * Cor escolhida pela escola do host (HU-PLT-004), ou `null`. Vai sem token, porque a tela de
 * entrada também usa a marca. Se a API falhar, a página abre com a cor padrão.
 */
export const getBrandColor = cache(async (): Promise<string | null> => {
  const context = await getPageRequestContext();
  if (context.hostKind !== "tenant" || !context.tenantSlug) return null;
  const result = await callApi("GET", "institution/branding/", undefined, {
    config: getServerConfig(),
    tenantSlug: context.tenantSlug,
    requestId: ensureRequestId(context.requestId ?? null),
  });
  if (result.kind !== "response" || result.status !== 200) return null;
  return (result.body as components["schemas"]["Branding"]).primary_color;
});
