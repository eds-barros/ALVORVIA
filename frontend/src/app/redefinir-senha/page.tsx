import type { Metadata } from "next";

import { AuthCard } from "@/components/auth/auth-card";
import { ResetPasswordForm } from "@/components/auth/password-forms";
import { InlineAlert } from "@/components/ui/inline-alert";
import { getPageRequestContext } from "@/lib/server/request-context";

export const metadata: Metadata = { title: "Nova senha", referrer: "no-referrer" };

export default async function ResetPasswordPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const [{ hostKind, tenantSlug }, params] = await Promise.all([
    getPageRequestContext(),
    searchParams,
  ]);
  const uid = typeof params.uid === "string" ? params.uid : "";
  const token = typeof params.token === "string" ? params.token : "";
  return (
    <AuthCard
      brand={hostKind === "console" ? "ALVORVIA · Console" : (tenantSlug ?? "ALVORVIA")}
      title="Criar nova senha"
    >
      {uid && token ? (
        <ResetPasswordForm uid={uid} token={token} />
      ) : (
        <InlineAlert tone="danger" title="Link incompleto">
          Abra o link exatamente como recebido no e-mail ou{" "}
          <a href="/esqueci-senha" className="text-link font-medium underline">
            peça um novo link
          </a>
          .
        </InlineAlert>
      )}
    </AuthCard>
  );
}
