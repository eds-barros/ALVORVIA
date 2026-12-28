"use client";

import * as DialogPrimitive from "@radix-ui/react-dialog";
import { Menu, X } from "lucide-react";
import { useState } from "react";

import type { NavItem } from "@/lib/navigation";

import { SchoolMark } from "./school-mark";
import { SidebarNav } from "./sidebar-nav";

/** Menu lateral em gaveta para telas pequenas no backoffice (desktop primeiro, mas utilizável no celular). */
export function MobileNav({
  items,
  pathname,
  institutionName,
  logoUrl,
}: {
  items: readonly NavItem[];
  pathname: string;
  institutionName: string;
  logoUrl?: string | null;
}) {
  const [open, setOpen] = useState(false);
  return (
    <DialogPrimitive.Root open={open} onOpenChange={setOpen}>
      <DialogPrimitive.Trigger
        aria-label="Abrir menu"
        className="state-layer inline-flex size-10 items-center justify-center rounded-full md:hidden"
      >
        <Menu className="size-5" aria-hidden="true" />
      </DialogPrimitive.Trigger>
      <DialogPrimitive.Portal>
        <DialogPrimitive.Overlay className="fixed inset-0 z-40 bg-black/40" />
        <DialogPrimitive.Content
          data-theme="dark"
          className="bg-surface text-text shadow-1 fixed inset-y-0 left-0 z-50 flex w-80 max-w-[85vw] flex-col gap-2 rounded-r-lg p-3"
        >
          <div className="flex items-start justify-between gap-2">
            <DialogPrimitive.Title className="sr-only">Menu</DialogPrimitive.Title>
            <span aria-hidden="true" className="size-10 shrink-0" />
            <SchoolMark name={institutionName} logoUrl={logoUrl} />
            <DialogPrimitive.Close
              aria-label="Fechar menu"
              className="text-text-muted state-layer inline-flex size-10 items-center justify-center rounded-full"
            >
              <X className="size-5" aria-hidden="true" />
            </DialogPrimitive.Close>
          </div>
          <DialogPrimitive.Description className="sr-only">
            Navegação principal
          </DialogPrimitive.Description>
          <div className="min-h-0 flex-1 [scrollbar-width:thin] [scrollbar-color:var(--md-outline)_transparent] overflow-y-auto overscroll-contain">
            <SidebarNav items={items} pathname={pathname} onNavigate={() => setOpen(false)} />
          </div>
        </DialogPrimitive.Content>
      </DialogPrimitive.Portal>
    </DialogPrimitive.Root>
  );
}
