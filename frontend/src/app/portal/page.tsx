import { Inbox } from "lucide-react";
import type { Metadata } from "next";

import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";

export const metadata: Metadata = { title: "Início" };

export default function PortalHomePage() {
  return (
    <>
      <PageHeader title="Início" />
      <EmptyState
        icon={Inbox}
        title="Tudo em dia"
        description="Pendências, avisos e próximas parcelas aparecerão aqui."
      />
    </>
  );
}
