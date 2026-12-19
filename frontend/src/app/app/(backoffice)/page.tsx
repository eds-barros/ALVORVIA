import { LayoutDashboard } from "lucide-react";
import type { Metadata } from "next";

import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";

export const metadata: Metadata = { title: "Início" };

export default function BackofficeHomePage() {
  return (
    <>
      <PageHeader title="Início" description="Resumo do seu dia na instituição." />
      <EmptyState
        icon={LayoutDashboard}
        title="Seu painel aparecerá aqui"
        description="Os indicadores do seu perfil serão exibidos conforme os módulos forem habilitados para a instituição."
      />
    </>
  );
}
