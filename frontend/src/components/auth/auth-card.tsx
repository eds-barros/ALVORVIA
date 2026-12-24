import type { ReactNode } from "react";

import { Card, CardContent } from "@/components/ui/card";

/** Telas públicas de autenticação (T-001 a T-005): capa de caderno com a etiqueta ao centro. */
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
    <main
      id="conteudo"
      className="bg-sidebar flex min-h-dvh flex-col items-center justify-center gap-6 p-4"
    >
      <p className="font-display text-2xl font-semibold text-white">{brand}</p>
      <Card className="outline-surface/40 w-full max-w-sm outline-1 outline-offset-4">
        <CardContent className="flex flex-col gap-4 pt-6">
          {title ? <h1 className="text-2xl font-semibold">{title}</h1> : null}
          {description ? <p className="text-text-muted text-sm">{description}</p> : null}
          {children}
        </CardContent>
      </Card>
    </main>
  );
}
