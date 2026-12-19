import type { ReactNode } from "react";

import { Button } from "./button";

/**
 * Barra de filtros de lista. É um formulário GET: os filtros ficam na URL (compartilháveis)
 * e a página é renderizada de novo no servidor.
 */
export function FilterBar({ children, clearHref }: { children: ReactNode; clearHref: string }) {
  return (
    <form
      method="get"
      role="search"
      className="mb-4 flex flex-col gap-3 sm:flex-row sm:flex-wrap sm:items-end"
    >
      {children}
      <div className="flex gap-2">
        <Button type="submit" variant="secondary">
          Filtrar
        </Button>
        <Button asChild variant="ghost">
          <a href={clearHref}>Limpar</a>
        </Button>
      </div>
    </form>
  );
}
