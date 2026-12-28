import * as React from "react";

import { ScrollRegion } from "@/components/ui/scroll-region";
import { cn } from "@/lib/utils";

/**
 * Tabela de dados (padrão lista, wireframe backoffice). Rola na horizontal em telas
 * estreitas; a legenda descreve o conteúdo para leitores de tela.
 */
export function Table({
  caption,
  className,
  children,
}: {
  caption: string;
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <ScrollRegion
      label={caption}
      className={cn(
        "border-border bg-surface relative overflow-x-auto rounded-md border",
        className,
      )}
    >
      <table className="w-full border-collapse text-left text-sm">
        <caption className="sr-only">{caption}</caption>
        {children}
      </table>
    </ScrollRegion>
  );
}

export function THead({ children }: { children: React.ReactNode }) {
  return (
    <thead className="border-border bg-surface-container text-text-muted border-b">
      {children}
    </thead>
  );
}

/** Linhas pares em zebrado leve (`--surface-stripe`), nos temas claro e escuro. */
export function TBody({ children }: { children: React.ReactNode }) {
  return (
    <tbody className="divide-border [&>tr:nth-child(even)]:bg-surface-stripe divide-y">
      {children}
    </tbody>
  );
}

export function Th({ children, className }: { children?: React.ReactNode; className?: string }) {
  return (
    <th scope="col" className={cn("px-4 py-3 font-medium whitespace-nowrap", className)}>
      {children}
    </th>
  );
}

export function Td({ children, className }: { children?: React.ReactNode; className?: string }) {
  return <td className={cn("px-4 py-3 align-top", className)}>{children}</td>;
}
