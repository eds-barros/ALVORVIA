"use client";

import * as Popover from "@radix-ui/react-popover";
import { Bell, ChevronRight, Megaphone } from "lucide-react";
import Link from "next/link";

/**
 * Sino do cabeçalho: abre o painel de notificações. Hoje o painel só tem os comunicados não lidos;
 * os avisos do sistema entram com a rotina de notificações (DT-21).
 */
export function NotificationBell({ unreadAnnouncements }: { unreadAnnouncements: number }) {
  const count = unreadAnnouncements;
  return (
    <Popover.Root>
      <Popover.Trigger
        aria-label={
          count > 0 ? `Notificações: ${count} ${count === 1 ? "nova" : "novas"}` : "Notificações"
        }
        title="Notificações"
        className="state-layer relative inline-flex size-10 items-center justify-center rounded-full"
      >
        <Bell className="size-5" aria-hidden="true" />
        {count > 0 && (
          <span
            aria-hidden="true"
            className="bg-danger-solid text-on-danger-solid absolute top-0 right-0 min-w-4 rounded-full px-1 text-center text-xs leading-4 font-medium"
          >
            {count > 9 ? "9+" : count}
          </span>
        )}
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content
          align="end"
          sideOffset={4}
          collisionPadding={12}
          aria-label="Notificações"
          className="bg-surface-container text-text shadow-2 z-50 w-80 max-w-[calc(100vw-1.5rem)] rounded-lg py-2"
        >
          <p className="px-4 py-2 font-medium">Notificações</p>
          {count > 0 ? (
            <Popover.Close asChild>
              <Link
                href="/app/comunicados"
                className="hover:bg-surface-highest flex min-h-12 items-center gap-3 px-4 py-2 text-sm focus-visible:-outline-offset-2"
              >
                <Megaphone className="size-5 shrink-0" aria-hidden="true" />
                <span className="flex-1">
                  {count === 1 ? "1 comunicado não lido" : `${count} comunicados não lidos`}
                </span>
                <ChevronRight className="size-4" aria-hidden="true" />
              </Link>
            </Popover.Close>
          ) : (
            <p className="text-text-muted px-4 pt-1 pb-3 text-sm">Nenhuma notificação nova.</p>
          )}
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}
