import { ShieldX } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { StatusPage } from "@/components/layout/status-page";
import { Button } from "@/components/ui/button";

export const metadata: Metadata = { title: "Sem permissão" };

/** Estado "Sem permissão" (design system §5): explica o perfil necessário sem revelar dados. */
export default async function ForbiddenPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const { perfil } = await searchParams;
  const role = typeof perfil === "string" && /^[\p{L} ]{2,60}$/u.test(perfil) ? perfil : null;
  return (
    <StatusPage
      icon={ShieldX}
      title="Você não tem acesso a esta página"
      action={
        <Button asChild variant="secondary">
          <Link href="/">Voltar ao início</Link>
        </Button>
      }
    >
      {role
        ? `Esta página exige o perfil ${role}. Se precisar de acesso, fale com a administração da instituição.`
        : "Se precisar de acesso, fale com a administração da instituição."}
    </StatusPage>
  );
}
