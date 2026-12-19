import type { Metadata } from "next";

import { AuthCard } from "@/components/auth/auth-card";
import { ForgotPasswordForm } from "@/components/auth/password-forms";
import { getPageRequestContext } from "@/lib/server/request-context";

export const metadata: Metadata = { title: "Recuperar senha" };

export default async function ForgotPasswordPage() {
  const { hostKind, tenantSlug } = await getPageRequestContext();
  return (
    <AuthCard
      brand={hostKind === "console" ? "ALVORVIA · Console" : (tenantSlug ?? "ALVORVIA")}
      title="Recuperar senha"
      description="Informe o e-mail ou CPF cadastrado. Enviaremos um link para criar uma nova senha."
    >
      <ForgotPasswordForm />
    </AuthCard>
  );
}
