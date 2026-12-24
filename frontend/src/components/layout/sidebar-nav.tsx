import Link from "next/link";

import { activeNavItemId, type NavItem } from "@/lib/navigation";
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

export function SidebarNav({
  items,
  pathname,
  collapsed = false,
  label = "Menu principal",
  onNavigate,
}: SidebarNavProps) {
  const active = activeNavItemId(items, pathname);
  return (
    <nav aria-label={label}>
      <ul className="flex flex-col gap-1">
        {items.map((item) => {
          const isActive = item.id === active;
          return (
            <li key={item.id}>
              <Link
                href={item.href}
                aria-current={isActive ? "page" : undefined}
                onClick={onNavigate}
                title={collapsed ? item.label : undefined}
                className={cn(
                  "flex h-10 items-center gap-3 rounded-l-md px-3 text-sm",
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
    </nav>
  );
}
