import axe from "axe-core";

/**
 * Executa o axe no DOM renderizado. `color-contrast` fica desligado porque o jsdom não
 * calcula estilos; o contraste é verificado pelo addon a11y do Storybook (navegador) e pelos
 * testes de `lib/brand.ts`. `region` fica desligado porque componentes isolados não têm
 * landmarks de página.
 */
export async function axeViolations(container: Element): Promise<axe.Result[]> {
  const result = await axe.run(container, {
    rules: { "color-contrast": { enabled: false }, region: { enabled: false } },
  });
  return result.violations;
}

export function formatViolations(violations: axe.Result[]): string {
  return violations
    .map((v) => `${v.id}: ${v.help} → ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`)
    .join("\n");
}
