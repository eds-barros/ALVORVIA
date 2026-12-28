import type { ReactNode } from "react";

import { SchoolLogo } from "@/components/theme/school-logo";
import { cn } from "@/lib/utils";

/**
 * Telas públicas de acesso (T-001 a T-005): marca e título de um lado,
 * formulário do outro; no celular, uma coluna sem cartão.
 */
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
    <main id="conteudo" className="bg-surface sm:bg-frame flex min-h-dvh sm:p-6">
      <div className="bg-surface m-auto w-full max-w-md max-sm:mt-0 sm:rounded-xl sm:p-3 lg:grid lg:max-w-5xl lg:grid-cols-2">
        <div className="lg:bg-secondary-container lg:text-on-secondary-container flex flex-col items-start justify-between gap-4 rounded-lg px-6 pt-10 sm:px-8 lg:min-h-[32rem] lg:p-10">
          {logoUrl ? (
            <SchoolLogo src={logoUrl} alt={brand} className="h-20 max-w-full p-1 lg:h-28 lg:p-3" />
          ) : (
            <span
              aria-hidden="true"
              className="bg-primary-container text-on-primary-container flex size-14 items-center justify-center rounded-full text-xl lg:size-20 lg:text-2xl"
            >
              {brand.charAt(0).toUpperCase()}
            </span>
          )}
          <p
            // O logotipo já traz o nome da escola; no celular, repetir só empurraria o formulário.
            className={cn(
              "text-xl leading-tight text-balance lg:text-[2.75rem]",
              logoUrl && "max-lg:hidden",
            )}
          >
            {brand}
          </p>
        </div>
        <div className="flex min-w-0 flex-col gap-5 px-6 py-8 sm:px-8 lg:justify-center lg:p-10">
          {title ? <h1 className="text-xl font-normal">{title}</h1> : null}
          {description ? <p className="text-text-muted text-base">{description}</p> : null}
          {children}
        </div>
      </div>
    </main>
  );
}
