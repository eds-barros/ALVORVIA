import type { Meta, StoryObj } from "@storybook/react-vite";

import { Field } from "./field";
import { Input } from "./input";

const meta = {
  title: "Formulário/Field",
  component: Field,
  args: {
    id: "cpf",
    label: "CPF",
    children: (control) => <Input {...control} inputMode="numeric" />,
  },
} satisfies Meta<typeof Field>;

export default meta;
type Story = StoryObj<typeof meta>;

export const Default: Story = {};
export const WithHint: Story = { args: { hint: "Somente números. Ex.: 12345678909" } };
export const WithError: Story = {
  args: { error: "CPF inválido. Confira os dígitos e tente novamente." },
};
export const Optional: Story = {
  args: { id: "apelido", label: "Nome social", optional: true },
};
