import "server-only";

import { cache } from "react";

import type { components } from "@/lib/api/schema";
import { callApi } from "@/lib/auth/api";
import { getServerConfig } from "@/lib/config";
import { ensureRequestId } from "@/lib/request-id";
import { getPageRequestContext } from "@/lib/server/request-context";

type Branding = components["schemas"]["Branding"];

/**
 * Nome e cor da escola do host (HU-PLT-004), ou `null`. Vai sem token, porque a tela de
 * entrada também usa a marca. Se a API falhar, a página abre com a marca padrão.
 */
const getBranding = cache(async (): Promise<Branding | null> => {
  const context = await getPageRequestContext();
  if (context.hostKind !== "tenant" || !context.tenantSlug) return null;
  const result = await callApi("GET", "institution/branding/", undefined, {
    config: getServerConfig(),
    tenantSlug: context.tenantSlug,
    requestId: ensureRequestId(context.requestId ?? null),
  });
  if (result.kind !== "response" || result.status !== 200) return null;
  return result.body as Branding;
});

export async function getBrandColor(): Promise<string | null> {
  return (await getBranding())?.primary_color ?? null;
}

/** Nome mostrado nas telas de acesso; sem resposta da API, o identificador do endereço. */
export async function getBrandName(): Promise<string> {
  const { hostKind, tenantSlug } = await getPageRequestContext();
  if (hostKind === "console") return "ALVORVIA Console";
  return (await getBranding())?.display_name || tenantSlug || "ALVORVIA";
}
