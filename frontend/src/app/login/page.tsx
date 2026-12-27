import type { Metadata } from "next";

import { AuthCard } from "@/components/auth/auth-card";
import { LoginFlow } from "@/components/auth/login-flow";
import { safeNextPath } from "@/lib/routing";
import { getBrandName } from "@/lib/server/branding";
import { getPageRequestContext } from "@/lib/server/request-context";

export const metadata: Metadata = { title: "Entrar" };

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const [{ hostKind }, brand, params] = await Promise.all([
    getPageRequestContext(),
    getBrandName(),
    searchParams,
  ]);
  const fallback = hostKind === "console" ? "/console" : "/app";
  const next = typeof params.next === "string" ? params.next : undefined;

  return (
    <AuthCard brand={brand}>
      <LoginFlow nextPath={safeNextPath(next, fallback)} />
    </AuthCard>
  );
}
