import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/** Placeholder no formato final do conteúdo (estado "Carregando", §5). */
export function Skeleton({ className }: { className?: string }) {
  return (
    <div
      aria-hidden="true"
      className={cn("bg-surface-muted animate-pulse rounded-md", className)}
    />
  );
}

/** Região de carregamento anunciada a leitores de tela. */
export function LoadingRegion({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div role="status" aria-live="polite" aria-busy="true">
      <span className="sr-only">{label}</span>
      {children}
    </div>
  );
}
