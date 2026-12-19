import { composeStories } from "@storybook/react-vite";
import { render } from "@testing-library/react";
import type React from "react";
import { describe, expect, it } from "vitest";

import { axeViolations, formatViolations } from "@/test/axe";

/**
 * Executa o axe em todas as stories do design system (ADR-0020, RNF-USA-01).
 * Novas stories entram automaticamente nesta verificação.
 */
type StoryModule = Parameters<typeof composeStories>[0];

const modules = import.meta.glob<StoryModule>("../**/*.stories.tsx", { eager: true });

describe.each(Object.entries(modules))("%s", (_file, module) => {
  const stories = Object.entries(composeStories(module)) as [string, React.ComponentType][];

  it.each(stories)("%s não tem violações de acessibilidade", async (_name, Story) => {
    const { baseElement } = render(<Story />);
    const violations = await axeViolations(baseElement);
    expect(violations, formatViolations(violations)).toEqual([]);
  });
});
