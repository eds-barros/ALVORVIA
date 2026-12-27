import type { Metadata } from "next";

import { AuthCard } from "@/components/auth/auth-card";
import { ForgotPasswordForm } from "@/components/auth/password-forms";
import { getAccessBrand } from "@/lib/server/branding";

export const metadata: Metadata = { title: "Recuperar senha" };

export default async function ForgotPasswordPage() {
  return (
    <AuthCard
      {...await getAccessBrand()}
      title="Recuperar senha"
      description="Informe o e-mail ou CPF cadastrado. Enviaremos um link para criar uma nova senha."
    >
      <ForgotPasswordForm />
    </AuthCard>
  );
}
