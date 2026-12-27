import type { Metadata } from "next";

import { AuthCard } from "@/components/auth/auth-card";
import { ResetPasswordForm } from "@/components/auth/password-forms";
import { InlineAlert } from "@/components/ui/inline-alert";
import { getAccessBrand } from "@/lib/server/branding";

export const metadata: Metadata = { title: "Nova senha", referrer: "no-referrer" };

export default async function ResetPasswordPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const [brand, params] = await Promise.all([getAccessBrand(), searchParams]);
  const uid = typeof params.uid === "string" ? params.uid : "";
  const token = typeof params.token === "string" ? params.token : "";
  return (
    <AuthCard {...brand} title="Criar nova senha">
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
