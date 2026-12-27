import "server-only";

import { cache } from "react";

import type { components } from "@/lib/api/schema";
import { callApi } from "@/lib/auth/api";
import { getServerConfig } from "@/lib/config";
import { ensureRequestId } from "@/lib/request-id";
import { getPageRequestContext } from "@/lib/server/request-context";

type Branding = components["schemas"]["Branding"];

/**
 * Nome, cor e logotipo da escola do host (HU-PLT-004), ou `null`. Vai sem token, porque a tela de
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

/** Endereço do logotipo, ou `null`. A versão no endereço renova o cache a cada envio. */
export async function getLogoUrl(): Promise<string | null> {
  const version = (await getBranding())?.logo_version;
  return version ? `/api/bff/institution/branding/logo?v=${version}` : null;
}

/** Nome e logotipo das telas de acesso; sem resposta da API, o identificador do endereço. */
export async function getAccessBrand(): Promise<{ brand: string; logoUrl: string | null }> {
  const { hostKind, tenantSlug } = await getPageRequestContext();
  if (hostKind === "console") return { brand: "ALVORVIA Console", logoUrl: null };
  const brand = (await getBranding())?.display_name || tenantSlug || "ALVORVIA";
  return { brand, logoUrl: await getLogoUrl() };
}
