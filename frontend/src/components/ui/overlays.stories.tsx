import type { Meta, StoryObj } from "@storybook/react-vite";
import { useState } from "react";

import { Button } from "./button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./card";
import { ConfirmDialog } from "./dialog";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "./tabs";

const meta = { title: "Estrutura/Card, Tabs e Dialog" } satisfies Meta;
export default meta;
type Story = StoryObj<typeof meta>;

export const CardExample: Story = {
  render: () => (
    <Card className="max-w-sm">
      <CardHeader>
        <CardTitle>Parcela de março</CardTitle>
        <CardDescription>Vencimento em 10/03/2027</CardDescription>
      </CardHeader>
      <CardContent>R$ 1.234,56</CardContent>
    </Card>
  ),
};

export const StudentTabs: Story = {
  render: () => (
    <Tabs defaultValue="dados">
      <TabsList aria-label="Ficha do aluno">
        <TabsTrigger value="dados">Dados</TabsTrigger>
        <TabsTrigger value="familia">Família</TabsTrigger>
        <TabsTrigger value="saude">Saúde</TabsTrigger>
      </TabsList>
      <TabsContent value="dados">Dados cadastrais.</TabsContent>
      <TabsContent value="familia">Responsáveis.</TabsContent>
      <TabsContent value="saude">Acesso registrado em auditoria.</TabsContent>
    </Tabs>
  ),
};

function ConfirmExample() {
  const [open, setOpen] = useState(true);
  return (
    <>
      <Button variant="danger" onClick={() => setOpen(true)}>
        Cancelar matrícula
      </Button>
      <ConfirmDialog
        open={open}
        onOpenChange={setOpen}
        title="Cancelar a matrícula de Ana Souza?"
        consequence="As parcelas futuras serão canceladas e a vaga ficará livre. A matrícula poderá ser reativada em até 30 dias."
        confirmLabel="Cancelar matrícula"
        cancelLabel="Manter matrícula"
        destructive
        onConfirm={() => setOpen(false)}
      />
    </>
  );
}

export const Confirm: Story = { render: () => <ConfirmExample /> };
