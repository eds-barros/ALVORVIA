import { fileURLToPath } from "node:url";

import type { StorybookConfig } from "@storybook/react-vite";
import tailwindcss from "@tailwindcss/vite";

/**
 * Storybook do design system (ADR-0020). Usa Vite puro: os componentes de `components/ui` e
 * `components/layout` não dependem do servidor Next. `next/link` é substituído por um `<a>` e `next/navigation`, por um roteador simulado.
 */
const config: StorybookConfig = {
  stories: ["../src/**/*.mdx", "../src/**/*.stories.@(ts|tsx)"],
  addons: ["@storybook/addon-a11y", "@storybook/addon-docs"],
  framework: { name: "@storybook/react-vite", options: {} },
  core: { disableTelemetry: true },
  async viteFinal(viteConfig) {
    const { mergeConfig } = await import("vite");
    return mergeConfig(viteConfig, {
      plugins: [tailwindcss()],
      resolve: {
        alias: {
          "@": fileURLToPath(new URL("../src", import.meta.url)),
          "next/link": fileURLToPath(new URL("../src/test/mocks/next-link.tsx", import.meta.url)),
          "next/navigation": fileURLToPath(
            new URL("../src/test/mocks/next-navigation.ts", import.meta.url),
          ),
        },
      },
    });
  },
};

export default config;
