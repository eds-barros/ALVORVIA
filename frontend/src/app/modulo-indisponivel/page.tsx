import { PackageX } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { StatusPage } from "@/components/layout/status-page";
import { Button } from "@/components/ui/button";

export const metadata: Metadata = { title: "Módulo não contratado" };

/** Estado "Módulo não contratado" (design system §5, HU-PLT-002). */
export default function ModuleUnavailablePage() {
  return (
    <StatusPage
      icon={PackageX}
      title="Este recurso não está disponível"
      action={
        <Button asChild variant="secondary">
          <Link href="/">Voltar ao início</Link>
        </Button>
      }
    >
      O módulo não faz parte do plano contratado pela instituição. A administração da instituição
      pode solicitar a contratação.
    </StatusPage>
  );
}
