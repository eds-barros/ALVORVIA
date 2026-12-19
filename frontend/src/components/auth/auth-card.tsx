import type { ReactNode } from "react";

import { Card, CardContent } from "@/components/ui/card";

/** Moldura das telas públicas de autenticação (T-001 a T-005). */
export function AuthCard({
  brand,
  title,
  description,
  children,
}: {
  /** Nome exibido acima do cartão: instituição (host do tenant) ou ALVORVIA (Console). */
  brand: string;
  /** Título da página; omitido quando o conteúdo já traz o próprio `h1`. */
  title?: string;
  description?: string;
  children: ReactNode;
}) {
  return (
    <main id="conteudo" className="flex min-h-dvh flex-col items-center justify-center gap-6 p-4">
      <p className="text-text-muted text-sm font-semibold tracking-wide uppercase">{brand}</p>
      <Card className="w-full max-w-sm">
        <CardContent className="flex flex-col gap-4 pt-6">
          {title ? <h1 className="text-2xl font-semibold">{title}</h1> : null}
          {description ? <p className="text-text-muted text-sm">{description}</p> : null}
          {children}
        </CardContent>
      </Card>
    </main>
  );
}
