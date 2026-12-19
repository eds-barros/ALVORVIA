import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";

/** Página de estado em tela cheia (403, módulo não contratado, 404, erro). */
export function StatusPage({
  icon: Icon,
  title,
  children,
  action,
}: {
  icon: LucideIcon;
  title: string;
  children: ReactNode;
  action?: ReactNode;
}) {
  return (
    <main id="conteudo" className="flex min-h-dvh items-center justify-center p-6">
      <div className="flex max-w-md flex-col items-center gap-4 text-center">
        <Icon className="text-text-muted size-12" aria-hidden="true" />
        <h1 className="text-text text-xl font-semibold">{title}</h1>
        <div className="text-text-muted">{children}</div>
        {action}
      </div>
    </main>
  );
}
