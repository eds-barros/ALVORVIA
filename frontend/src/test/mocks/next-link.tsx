import type { AnchorHTMLAttributes, ReactNode } from "react";

/**
 * Substituto de `next/link` para testes (Vitest) e Storybook (Vite puro), onde o roteador do
 * Next não existe. Renderiza o mesmo `<a>` que o componente real.
 */
type Props = Omit<AnchorHTMLAttributes<HTMLAnchorElement>, "href"> & {
  href: string | { pathname?: string };
  children?: ReactNode;
  prefetch?: boolean | null;
  replace?: boolean;
  scroll?: boolean;
};

export default function Link({
  href,
  children,
  prefetch: _p,
  replace: _r,
  scroll: _s,
  ...rest
}: Props) {
  const url = typeof href === "string" ? href : (href.pathname ?? "#");
  return (
    <a href={url} {...rest}>
      {children}
    </a>
  );
}
