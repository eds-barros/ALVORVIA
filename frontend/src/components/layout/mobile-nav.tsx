"use client";

import * as DialogPrimitive from "@radix-ui/react-dialog";
import { Menu, X } from "lucide-react";
import { useState } from "react";

import type { NavItem } from "@/lib/navigation";

import { SidebarNav } from "./sidebar-nav";

/** Menu lateral em gaveta para telas pequenas no backoffice (desktop primeiro, mas utilizável no celular). */
export function MobileNav({ items, pathname }: { items: readonly NavItem[]; pathname: string }) {
  const [open, setOpen] = useState(false);
  return (
    <DialogPrimitive.Root open={open} onOpenChange={setOpen}>
      <DialogPrimitive.Trigger
        aria-label="Abrir menu"
        className="inline-flex rounded-md p-2 hover:bg-black/10 md:hidden"
      >
        <Menu className="size-5" aria-hidden="true" />
      </DialogPrimitive.Trigger>
      <DialogPrimitive.Portal>
        <DialogPrimitive.Overlay className="fixed inset-0 z-40 bg-black/50" />
        <DialogPrimitive.Content className="bg-sidebar shadow-2 fixed inset-y-0 left-0 z-50 flex w-72 flex-col gap-4 py-4 pl-4">
          <div className="flex items-center justify-between pr-4">
            <DialogPrimitive.Title className="font-semibold text-white">Menu</DialogPrimitive.Title>
            <DialogPrimitive.Close
              aria-label="Fechar menu"
              className="text-sidebar-text hover:bg-sidebar-hover rounded-md p-2 hover:text-white"
            >
              <X className="size-5" aria-hidden="true" />
            </DialogPrimitive.Close>
          </div>
          <DialogPrimitive.Description className="sr-only">
            Navegação principal
          </DialogPrimitive.Description>
          <div className="-mb-4 min-h-0 flex-1 overflow-y-auto pb-4">
            <SidebarNav items={items} pathname={pathname} onNavigate={() => setOpen(false)} />
          </div>
        </DialogPrimitive.Content>
      </DialogPrimitive.Portal>
    </DialogPrimitive.Root>
  );
}
