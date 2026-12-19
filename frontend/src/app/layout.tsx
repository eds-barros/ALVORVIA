import type { Metadata, Viewport } from "next";
import { cookies } from "next/headers";
import { connection } from "next/server";
import type { ReactNode } from "react";

import { ThemeProvider } from "@/components/theme/theme-provider";
import { parseTheme, THEME_COOKIE, themeAttribute } from "@/lib/theme";
import "@/styles/globals.css";

export const metadata: Metadata = {
  title: { default: "ALVORVIA", template: "%s · ALVORVIA" },
  description: "ALVORVIA Gestão Educacional",
  robots: { index: false, follow: false },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#1d4ed8",
};

/**
 * Toda página é renderizada por requisição: o nonce da CSP muda a cada resposta e o Next só
 * o aplica aos scripts em renderização dinâmica (ADR-0022).
 */
export default async function RootLayout({ children }: { children: ReactNode }) {
  await connection();
  const theme = parseTheme((await cookies()).get(THEME_COOKIE)?.value);
  return (
    <html lang="pt-BR" data-theme={themeAttribute(theme)}>
      <body className="min-h-dvh antialiased">
        <ThemeProvider initialTheme={theme}>{children}</ThemeProvider>
      </body>
    </html>
  );
}
