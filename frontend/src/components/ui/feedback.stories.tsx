import type { Meta, StoryObj } from "@storybook/react-vite";
import { Users } from "lucide-react";

import { Button } from "./button";
import { EmptyState } from "./empty-state";
import { InlineAlert } from "./inline-alert";
import { LoadingRegion, Skeleton } from "./skeleton";
import { StatusBadge } from "./status-badge";

const meta = { title: "Feedback/Estados de tela" } satisfies Meta;
export default meta;
type Story = StoryObj<typeof meta>;

export const Badges: Story = {
  render: () => (
    <div className="flex flex-wrap gap-2">
      <StatusBadge tone="success">Paga</StatusBadge>
      <StatusBadge tone="warning">A vencer</StatusBadge>
      <StatusBadge tone="danger">Vencida</StatusBadge>
      <StatusBadge tone="info">Em análise</StatusBadge>
      <StatusBadge tone="neutral">Cancelada</StatusBadge>
    </div>
  ),
};

export const NetworkError: Story = {
  render: () => (
    <InlineAlert
      tone="danger"
      title="Não foi possível carregar os alunos"
      action={<Button variant="secondary">Tentar novamente</Button>}
    >
      Verifique sua conexão. Se o problema continuar, informe o código ao suporte.
    </InlineAlert>
  ),
};

export const Warning: Story = {
  render: () => (
    <InlineAlert tone="warning" title="Diário fechado">
      O período foi encerrado em 30/06. Os campos estão disponíveis apenas para consulta.
    </InlineAlert>
  ),
};

export const Empty: Story = {
  render: () => (
    <EmptyState
      icon={Users}
      title="Nenhum aluno nesta turma"
      description="Os alunos aparecem aqui depois de matriculados."
      action={<Button>Matricular aluno</Button>}
    />
  ),
};

export const Loading: Story = {
  render: () => (
    <LoadingRegion label="Carregando alunos">
      <div className="flex flex-col gap-2">
        <Skeleton className="h-10 w-full" />
        <Skeleton className="h-10 w-full" />
        <Skeleton className="h-10 w-2/3" />
      </div>
    </LoadingRegion>
  ),
};
