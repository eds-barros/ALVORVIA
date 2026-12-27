import { Bell } from "lucide-react";
import Link from "next/link";

/** Sino do cabeçalho: leva aos comunicados recebidos e mostra quantos faltam ler. */
export function InboxBell({ unread }: { unread: number }) {
  const label =
    unread > 0
      ? `Meus comunicados: ${unread} ${unread === 1 ? "não lido" : "não lidos"}`
      : "Meus comunicados";
  return (
    <Link
      href="/app/comunicados"
      aria-label={label}
      title={label}
      className="relative inline-flex rounded-md p-2 hover:bg-black/10"
    >
      <Bell className="size-5" aria-hidden="true" />
      {unread > 0 && (
        <span
          aria-hidden="true"
          className="bg-danger-solid absolute top-0 right-0 min-w-4 rounded-full px-1 text-center text-xs leading-4 font-bold text-white"
        >
          {unread > 9 ? "9+" : unread}
        </span>
      )}
    </Link>
  );
}
