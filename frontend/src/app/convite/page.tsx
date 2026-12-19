import type { Metadata } from "next";

import { AuthCard } from "@/components/auth/auth-card";
import { InvitationForm } from "@/components/auth/password-forms";
import { InlineAlert } from "@/components/ui/inline-alert";
import { getPageRequestContext } from "@/lib/server/request-context";

export const metadata: Metadata = { title: "Aceitar convite", referrer: "no-referrer" };

export default async function InvitationPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const [{ tenantSlug }, params] = await Promise.all([getPageRequestContext(), searchParams]);
  const token = typeof params.token === "string" ? params.token : "";
  return (
    <AuthCard
      brand={tenantSlug ?? "ALVORVIA"}
      title="Aceitar convite"
      description="Defina sua senha para acessar a instituição."
    >
      {token ? (
        <InvitationForm token={token} />
      ) : (
        <InlineAlert tone="danger" title="Link incompleto">
          Abra o link exatamente como recebido no e-mail.
        </InlineAlert>
      )}
    </AuthCard>
  );
}
