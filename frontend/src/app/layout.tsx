import type { Metadata, Viewport } from "next";
import { cookies } from "next/headers";
import { connection } from "next/server";
import type { CSSProperties, ReactNode } from "react";

import { ThemeProvider } from "@/components/theme/theme-provider";
import { brandVars } from "@/lib/brand";
import { getBrandColor } from "@/lib/server/branding";
import { parseTheme, THEME_COOKIE, themeAttribute } from "@/lib/theme";
import "@fontsource-variable/atkinson-hyperlegible-next";
import "@fontsource-variable/besley";
import "@/styles/globals.css";

export const metadata: Metadata = {
  title: { default: "ALVORVIA", template: "%s · ALVORVIA" },
  description: "ALVORVIA Gestão Educacional",
  robots: { index: false, follow: false },
  icons: { icon: "/icons/icon.svg" },
};

export async function generateViewport(): Promise<Viewport> {
  const themeColor = brandVars(await getBrandColor())["--brand-primary"];
  return { width: "device-width", initialScale: 1, ...(themeColor ? { themeColor } : {}) };
}

/**
 * Toda página é renderizada por requisição: o nonce da CSP muda a cada resposta e o Next só
 * o aplica aos scripts em renderização dinâmica (ADR-0022).
 */
export default async function RootLayout({ children }: { children: ReactNode }) {
  await connection();
  const [jar, brandColor] = await Promise.all([cookies(), getBrandColor()]);
  const theme = parseTheme(jar.get(THEME_COOKIE)?.value);
  return (
    <html
      lang="pt-BR"
      data-theme={themeAttribute(theme)}
      style={brandVars(brandColor) as CSSProperties}
    >
      <body className="min-h-dvh antialiased">
        <ThemeProvider initialTheme={theme}>{children}</ThemeProvider>
      </body>
    </html>
  );
}
