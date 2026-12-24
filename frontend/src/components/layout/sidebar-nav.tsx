"use client";

import { ChevronDown } from "lucide-react";
import Link from "next/link";
import { useId, useState } from "react";

import { activeNavItemId, navGroups, type NavGroup, type NavItem } from "@/lib/navigation";
import { cn } from "@/lib/utils";

import { NavIcon } from "./nav-icon";

export interface SidebarNavProps {
  items: readonly NavItem[];
  pathname: string;
  collapsed?: boolean;
  label?: string;
  /** Chamado ao escolher um item (fecha a gaveta no celular). */
  onNavigate?: () => void;
}

/** Menu lateral por categoria. Cada categoria pode ser fechada; todas começam abertas. */
export function SidebarNav({
  items,
  pathname,
  collapsed = false,
  label = "Menu principal",
  onNavigate,
}: SidebarNavProps) {
  const active = activeNavItemId(items, pathname);
  const baseId = useId();
  const [closed, setClosed] = useState<ReadonlySet<string>>(new Set());

  function toggle(name: string) {
    setClosed((current) => {
      const next = new Set(current);
      if (!next.delete(name)) next.add(name);
      return next;
    });
  }

  function list(group: NavGroup, id: string) {
    return (
      <ul id={id} aria-label={group.label ?? undefined} className="flex flex-col gap-0.5">
        {group.items.map((item) => {
          const isActive = item.id === active;
          return (
            <li key={item.id}>
              <Link
                href={item.href}
                aria-current={isActive ? "page" : undefined}
                onClick={onNavigate}
                title={collapsed ? item.label : undefined}
                className={cn(
                  "flex h-10 items-center gap-3 rounded-l-md px-3 text-sm md:h-9",
                  isActive
                    ? "bg-bg text-text font-bold"
                    : "text-sidebar-text hover:bg-sidebar-hover font-medium hover:text-white",
                  collapsed && "justify-center px-0",
                )}
              >
                <NavIcon name={item.icon} className="size-5 shrink-0" />
                <span className={cn(collapsed && "sr-only")}>{item.label}</span>
              </Link>
            </li>
          );
        })}
      </ul>
    );
  }

  return (
    <nav aria-label={label} className="flex flex-col gap-3">
      {navGroups(items).map((group, index) => {
        const id = `${baseId}-${index}`;
        const name = group.label;
        if (name === null) return <div key="_">{list(group, id)}</div>;
        if (collapsed) {
          // Só ícones: um traço separa as categorias.
          return (
            <div key={name} className="border-sidebar-text/25 border-t pt-3">
              {list(group, id)}
            </div>
          );
        }
        const open = !closed.has(name);
        const holdsActive = group.items.some((item) => item.id === active);
        return (
          <div key={name}>
            <button
              type="button"
              aria-expanded={open}
              aria-controls={id}
              onClick={() => toggle(name)}
              className={cn(
                "hover:bg-sidebar-hover mb-0.5 flex h-8 w-full items-center justify-between rounded-l-md px-3 text-left text-xs hover:text-white",
                !open && holdsActive ? "font-bold text-white" : "text-sidebar-text/80 font-medium",
              )}
            >
              {name}
              <ChevronDown
                aria-hidden="true"
                className={cn("size-4 transition-transform", !open && "-rotate-90")}
              />
            </button>
            <div hidden={!open}>{list(group, id)}</div>
          </div>
        );
      })}
    </nav>
  );
}
