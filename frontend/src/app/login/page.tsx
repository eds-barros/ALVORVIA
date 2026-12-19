import type { Metadata } from "next";

import { AuthCard } from "@/components/auth/auth-card";
import { LoginFlow } from "@/components/auth/login-flow";
import { safeNextPath } from "@/lib/routing";
import { getPageRequestContext } from "@/lib/server/request-context";

export const metadata: Metadata = { title: "Entrar" };

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const [{ hostKind, tenantSlug }, params] = await Promise.all([
    getPageRequestContext(),
    searchParams,
  ]);
  const fallback = hostKind === "console" ? "/console" : "/app";
  const next = typeof params.next === "string" ? params.next : undefined;
  // A marca da instituição (HU-PLT-004) chega no C1C; até lá, o identificador do host.
  const brand = hostKind === "console" ? "ALVORVIA · Console" : (tenantSlug ?? "ALVORVIA");

  return (
    <AuthCard brand={brand}>
      <LoginFlow nextPath={safeNextPath(next, fallback)} />
    </AuthCard>
  );
}
