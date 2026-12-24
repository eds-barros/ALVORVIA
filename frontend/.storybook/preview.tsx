import type { Decorator, Preview } from "@storybook/react-vite";

import { brandVars } from "../src/lib/brand";
import "@fontsource-variable/atkinson-hyperlegible-next";
import "@fontsource-variable/besley";
import "../src/styles/globals.css";

function brandCss(brand: string | null): string {
  const vars = Object.entries(brandVars(brand)).map(([name, value]) => `${name}:${value}`);
  return `:root{${vars.join(";")}}`;
}

/** Simula a marca do tenant trocando apenas as variáveis CSS (design system §3.1). */
const withBrand: Decorator = (Story, context) => {
  const brand = context.globals.brand as string | undefined;
  return (
    <>
      <style>{brandCss(brand && brand !== "padrao" ? brand : null)}</style>
      <Story />
    </>
  );
};

/** Aplica o tema (claro/escuro) como na aplicação: atributo `data-theme` no <html>. */
const withTheme: Decorator = (Story, context) => {
  const theme = context.globals.theme as string | undefined;
  if (theme === "dark" || theme === "light") document.documentElement.dataset.theme = theme;
  else delete document.documentElement.dataset.theme;
  return <Story />;
};

const preview: Preview = {
  decorators: [withBrand, withTheme],
  globalTypes: {
    theme: {
      description: "Tema claro ou escuro",
      toolbar: {
        title: "Tema",
        icon: "mirror",
        items: [
          { value: "light", title: "Claro" },
          { value: "dark", title: "Escuro" },
        ],
        dynamicTitle: true,
      },
    },
    brand: {
      description: "Cor primária do tenant",
      toolbar: {
        title: "Marca",
        icon: "paintbrush",
        items: [
          { value: "padrao", title: "Padrão da plataforma" },
          { value: "#047857", title: "Verde (#047857)" },
          { value: "#7c3aed", title: "Roxo (#7c3aed)" },
          { value: "#facc15", title: "Amarelo claro (#facc15)" },
        ],
        dynamicTitle: true,
      },
    },
  },
  initialGlobals: { brand: "padrao", theme: "light" },
  parameters: {
    layout: "padded",
    controls: { matchers: { color: /(background|color)$/i } },
    // Violações de acessibilidade falham o teste da story (RNF-USA-01).
    a11y: { test: "error" },
  },
};

export default preview;
