import type { ReactNode } from "react";

import { SchoolLogo } from "@/components/theme/school-logo";

import { TileWall } from "./tile-wall";

/** Telas públicas de acesso (T-001 a T-005): cartão com a marca da escola sobre os azulejos. */
export function AuthCard({
  brand,
  logoUrl = null,
  title,
  description,
  children,
}: {
  /** Nome em destaque: a instituição (endereço da escola) ou ALVORVIA (Console). */
  brand: string;
  /** Logotipo da escola; sem ele, a inicial do nome na cor da escola. */
  logoUrl?: string | null;
  /** Título da página; omitido quando o conteúdo já traz o próprio `h1`. */
  title?: string;
  description?: string;
  children: ReactNode;
}) {
  return (
    <main id="conteudo" className="flex min-h-dvh p-4">
      <TileWall />
      <div className="bg-surface shadow-2 relative m-auto w-full max-w-md rounded-2xl px-6 py-8 sm:px-10 sm:py-10">
        <div className="border-border mb-6 flex flex-col items-center gap-3 border-b pb-6 text-center">
          {logoUrl ? (
            <SchoolLogo src={logoUrl} alt={brand} className="h-28 max-w-full p-2" />
          ) : (
            <>
              <span
                aria-hidden="true"
                className="bg-brand text-brand-foreground font-display flex size-16 items-center justify-center rounded-lg text-2xl font-semibold"
              >
                {brand.charAt(0).toUpperCase()}
              </span>
              <p className="font-display text-lg leading-snug font-semibold text-balance">
                {brand}
              </p>
            </>
          )}
        </div>
        <div className="flex flex-col gap-5">
          {title ? <h1 className="text-xl font-semibold">{title}</h1> : null}
          {description ? <p className="text-text-muted text-base">{description}</p> : null}
          {children}
        </div>
      </div>
    </main>
  );
}
