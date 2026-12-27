import type { ReactNode } from "react";

/** Do halo ao miolo: raio e quanto da cor da escola entra em cada faixa do amanhecer. */
const RAYS = [
  [390, 40],
  [315, 58],
  [240, 78],
  [165, 100],
] as const;

/**
 * Amanhecer em faixas chapadas, na cor da escola: o "alvor" do nome do produto. O centro
 * fica na borda de baixo, que faz o papel do horizonte.
 */
function Sunrise() {
  return (
    <svg
      viewBox="0 0 800 400"
      preserveAspectRatio="xMidYMax meet"
      aria-hidden="true"
      className="h-28 w-full animate-[alvor_900ms_cubic-bezier(0.16,1,0.3,1)] md:absolute md:inset-x-0 md:bottom-0 md:h-[62%]"
    >
      {RAYS.map(([radius, share]) => (
        <circle
          key={radius}
          cx="400"
          cy="400"
          r={radius}
          fill={`color-mix(in oklab, var(--brand-primary) ${share}%, var(--sidebar-bg))`}
        />
      ))}
      <circle cx="400" cy="400" r="90" fill="#ffe3ae" />
    </svg>
  );
}

/** Telas públicas de acesso (T-001 a T-005): a escola de um lado, o formulário do outro. */
export function AuthCard({
  brand,
  title,
  description,
  children,
}: {
  /** Nome em destaque: a instituição (endereço da escola) ou ALVORVIA (Console). */
  brand: string;
  /** Título da página; omitido quando o conteúdo já traz o próprio `h1`. */
  title?: string;
  description?: string;
  children: ReactNode;
}) {
  return (
    <div className="bg-surface flex min-h-dvh flex-col md:grid md:grid-cols-2">
      <header className="bg-sidebar relative flex shrink-0 flex-col gap-4 overflow-hidden md:sticky md:top-0 md:block md:h-dvh">
        <p className="font-display relative line-clamp-3 px-6 pt-6 text-xl leading-tight font-semibold text-balance text-white md:px-12 md:pt-12 md:text-[clamp(2rem,3.6vw,3.25rem)]">
          {brand}
        </p>
        <Sunrise />
      </header>
      <main id="conteudo" className="flex flex-1 flex-col px-6 py-8 md:px-12">
        <div className="m-auto flex w-full max-w-sm flex-col gap-5">
          {title ? <h1 className="text-2xl font-semibold">{title}</h1> : null}
          {description ? <p className="text-text-muted text-base">{description}</p> : null}
          {children}
        </div>
        {brand.startsWith("ALVORVIA") ? null : (
          <p className="text-text-muted mt-8 text-center text-sm">ALVORVIA Gestão Educacional</p>
        )}
      </main>
    </div>
  );
}
