import { cn } from "@/lib/utils";

/**
 * Logotipo da escola. O fundo é branco nos dois temas: quase todo logotipo foi desenhado para
 * papel branco, e sumiria sobre a cor da escola ou no tema escuro.
 */
export function SchoolLogo({
  src,
  alt = "",
  className,
}: {
  src: string;
  /** Nome da escola, quando ele não aparece em texto ao lado. */
  alt?: string;
  className?: string;
}) {
  return (
    // eslint-disable-next-line @next/next/no-img-element -- servida pelo BFF, já pequena
    <img src={src} alt={alt} className={cn("rounded-md bg-white object-contain", className)} />
  );
}
