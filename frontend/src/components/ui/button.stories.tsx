import type { Meta, StoryObj } from "@storybook/react-vite";
import { Plus } from "lucide-react";

import { Button } from "./button";

const meta = {
  title: "Base/Button",
  component: Button,
  args: { children: "Matricular aluno" },
  argTypes: {
    variant: { control: "inline-radio", options: ["primary", "secondary", "ghost", "danger"] },
    size: { control: "inline-radio", options: ["sm", "md", "lg"] },
  },
} satisfies Meta<typeof Button>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Primary: Story = {};
export const Secondary: Story = { args: { variant: "secondary", children: "Cancelar" } };
export const Danger: Story = { args: { variant: "danger", children: "Cancelar matrícula" } };
export const WithIcon: Story = {
  args: {
    children: (
      <>
        <Plus aria-hidden="true" /> Novo aluno
      </>
    ),
  },
};
export const Loading: Story = { args: { loading: true, children: "Salvando" } };
export const TouchTarget: Story = { args: { size: "lg", children: "Copiar código PIX" } };
