"use client";

import * as DropdownMenu from "@radix-ui/react-dropdown-menu";
import { ChevronDown, LogOut, UserRound } from "lucide-react";
import { useState } from "react";

export interface UserMenuProps {
  displayName: string;
  /** Página "Minha conta" (senha, verificação em duas etapas e sessões). */
  accountHref?: string;
  /** Chamado após o logout; por padrão leva à página de login. */
  onSignedOut?: () => void;
}

export function UserMenu({ displayName, accountHref, onSignedOut }: UserMenuProps) {
  const [busy, setBusy] = useState(false);

  async function signOut() {
    setBusy(true);
    try {
      await fetch("/api/auth/logout", { method: "POST", credentials: "same-origin" });
    } finally {
      setBusy(false);
      if (onSignedOut) onSignedOut();
      // Navegação completa de propósito: descarta o cache do roteador com dados da sessão encerrada.
      // eslint-disable-next-line @next/next/no-location-assign-relative-destination
      else window.location.assign("/login");
    }
  }

  return (
    <DropdownMenu.Root>
      <DropdownMenu.Trigger className="inline-flex h-10 items-center gap-2 rounded-md px-3 text-sm font-medium hover:bg-black/10">
        <span className="max-w-28 truncate sm:max-w-60">{displayName}</span>
        <ChevronDown className="size-4" aria-hidden="true" />
      </DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content
          align="end"
          sideOffset={4}
          className="border-border bg-surface shadow-2 z-50 min-w-48 rounded-md border p-1"
        >
          {accountHref ? (
            <DropdownMenu.Item
              asChild
              className="text-text data-[highlighted]:bg-surface-muted flex h-10 cursor-pointer items-center gap-2 rounded-sm px-3 text-sm outline-none"
            >
              <a href={accountHref}>
                <UserRound className="size-4" aria-hidden="true" />
                Minha conta
              </a>
            </DropdownMenu.Item>
          ) : null}
          <DropdownMenu.Item
            disabled={busy}
            onSelect={() => void signOut()}
            className="text-text data-[highlighted]:bg-surface-muted flex h-10 cursor-pointer items-center gap-2 rounded-sm px-3 text-sm outline-none"
          >
            <LogOut className="size-4" aria-hidden="true" />
            Sair
          </DropdownMenu.Item>
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}
