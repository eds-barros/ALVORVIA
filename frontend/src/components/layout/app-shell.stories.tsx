import type { Meta, StoryObj } from "@storybook/react-vite";

import { EmptyState } from "@/components/ui/empty-state";
import { BACKOFFICE_NAV, PORTAL_NAV, TEACHER_NAV } from "@/lib/navigation";

import { AppShell } from "./app-shell";
import { PageHeader } from "./page-header";

const meta = {
  title: "Estrutura/AppShell",
  component: AppShell,
  parameters: { layout: "fullscreen" },
  args: {
    institutionName: "Colégio Alfa",
    navItems: BACKOFFICE_NAV,
    pathname: "/app/pessoas",
    children: (
      <>
        <PageHeader
          title="Alunos"
          breadcrumbs={[{ label: "Pessoas", href: "/app/pessoas" }, { label: "Alunos" }]}
        />
        <EmptyState
          title="Nenhum aluno encontrado"
          description="Ajuste os filtros ou cadastre um aluno."
        />
      </>
    ),
  },
} satisfies Meta<typeof AppShell>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Backoffice: Story = {};
export const Teacher: Story = {
  args: { navItems: TEACHER_NAV, pathname: "/app/professor", navigation: "responsive" },
};
export const Portal: Story = {
  args: { navItems: PORTAL_NAV, pathname: "/portal/financeiro", navigation: "bottom" },
};
