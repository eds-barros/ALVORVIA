import type { Meta, StoryObj } from "@storybook/react-vite";

import { evaluateBrandColor } from "@/lib/brand";

const meta = { title: "Fundamentos/Tokens" } satisfies Meta;
export default meta;
type Story = StoryObj<typeof meta>;

const COLORS = [
  "brand-primary",
  "bg",
  "surface",
  "surface-muted",
  "border",
  "text",
  "text-muted",
  "success",
  "warning",
  "danger",
  "info",
] as const;

export const Colors: Story = {
  render: () => (
    <ul className="grid grid-cols-2 gap-3 sm:grid-cols-4">
      {COLORS.map((name) => (
        <li key={name} className="flex items-center gap-2">
          <span
            className="border-border size-8 rounded-md border"
            style={{ background: `var(--${name})` }}
          />
          <code className="text-sm">--{name}</code>
        </li>
      ))}
    </ul>
  ),
};

export const BrandValidation: Story = {
  render: () => (
    <table className="text-sm">
      <caption className="pb-2 text-left font-semibold">
        Validação de contraste da marca (mínimo 4,5:1)
      </caption>
      <thead>
        <tr>
          <th className="pr-4 text-left">Cor</th>
          <th className="text-left">Resultado</th>
        </tr>
      </thead>
      <tbody>
        {["#1f5b4a", "#1d4ed8", "#047857", "#facc15", "#9ca3af", "#808080", "nao-e-cor"].map(
          (color) => {
            const result = evaluateBrandColor(color);
            return (
              <tr key={color}>
                <td className="pr-4 font-mono">{color}</td>
                <td>
                  {result.ok
                    ? `Aceita, texto ${result.foreground}, contraste ${result.ratio.toFixed(2)}:1`
                    : result.reason === "invalid_color"
                      ? "Cor inválida"
                      : `Recusada; sugestão ${result.suggestion}`}
                </td>
              </tr>
            );
          },
        )}
      </tbody>
    </table>
  ),
};
