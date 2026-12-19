import { CalendarDays } from "lucide-react";
import type { Metadata } from "next";

import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";

export const metadata: Metadata = { title: "Hoje" };

export default function TeacherTodayPage() {
  return (
    <>
      <PageHeader title="Hoje" description="Suas aulas do dia." />
      <EmptyState
        icon={CalendarDays}
        title="Nenhuma aula para hoje"
        description="Quando houver aulas atribuídas a você, elas aparecerão aqui com a chamada e o conteúdo."
      />
    </>
  );
}
