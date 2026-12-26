import { ChevronLeft, ChevronRight } from "lucide-react";
import Link from "next/link";

import { Button } from "./button";

/** Navegação entre páginas de uma lista. `href` monta o endereço e mantém os filtros. */
export function Pagination({
  page,
  pageSize,
  total,
  href,
}: {
  page: number;
  pageSize: number;
  total: number;
  href: (page: number) => string;
}) {
  const last = Math.max(1, Math.ceil(total / pageSize));
  if (last === 1) return null;
  return (
    <nav aria-label="Páginas" className="mt-4 flex flex-wrap items-center justify-between gap-3">
      <p className="text-text-muted text-sm">
        Página {page} de {last} · {total.toLocaleString("pt-BR")} registros
      </p>
      <div className="flex gap-2">
        {page > 1 ? (
          <Button asChild variant="secondary" size="sm">
            <Link href={href(page - 1)}>
              <ChevronLeft aria-hidden="true" />
              Anterior
            </Link>
          </Button>
        ) : null}
        {page < last ? (
          <Button asChild variant="secondary" size="sm">
            <Link href={href(page + 1)}>
              Próxima
              <ChevronRight aria-hidden="true" />
            </Link>
          </Button>
        ) : null}
      </div>
    </nav>
  );
}
