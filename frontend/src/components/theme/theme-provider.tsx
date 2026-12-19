"use client";

import * as React from "react";
import { createContext, useCallback, useContext, useMemo, useState } from "react";

import { applyTheme, type Theme } from "@/lib/theme";

interface ThemeContextValue {
  theme: Theme;
  setTheme: (theme: Theme) => void;
}

const ThemeContext = createContext<ThemeContextValue | null>(null);

/** Guarda a preferência lida pelo servidor no cookie e a atualiza quando o usuário troca. */
export function ThemeProvider({
  initialTheme,
  children,
}: {
  initialTheme: Theme;
  children: React.ReactNode;
}) {
  const [theme, setThemeState] = useState<Theme>(initialTheme);
  const setTheme = useCallback((next: Theme) => {
    applyTheme(next);
    setThemeState(next);
  }, []);
  const value = useMemo(() => ({ theme, setTheme }), [theme, setTheme]);
  return <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>;
}

/** Tema atual; fora do provider (ex.: Storybook), mantém o estado localmente. */
export function useTheme(): ThemeContextValue {
  const context = useContext(ThemeContext);
  const [local, setLocal] = useState<Theme>("system");
  const setLocalTheme = useCallback((next: Theme) => {
    applyTheme(next);
    setLocal(next);
  }, []);
  return context ?? { theme: local, setTheme: setLocalTheme };
}
