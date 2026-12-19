import Link from "next/link";

import { activeNavItemId, type NavItem } from "@/lib/navigation";
import { cn } from "@/lib/utils";

import { NavIcon } from "./nav-icon";

/** Barra inferior do portal e da área do professor no celular (arquitetura de informação §1). */
export interface BottomNavProps {
  items: readonly NavItem[];
  pathname: string;
  className?: string;
}

export function BottomNav({ items, pathname, className }: BottomNavProps) {
  const active = activeNavItemId(items, pathname);
  return (
    <nav
      aria-label="Navegação principal"
      className={cn(
        "border-border bg-surface fixed inset-x-0 bottom-0 z-30 border-t pb-[env(safe-area-inset-bottom)]",
        className,
      )}
    >
      <ul className="mx-auto flex max-w-lg">
        {items.map((item) => {
          const isActive = item.id === active;
          return (
            <li key={item.id} className="flex-1">
              <Link
                href={item.href}
                aria-current={isActive ? "page" : undefined}
                className={cn(
                  "text-text-muted flex min-h-14 flex-col items-center justify-center gap-0.5 text-xs",
                  isActive && "border-brand text-text border-t-2 font-semibold",
                )}
              >
                <NavIcon name={item.icon} className="size-5" />
                {item.label}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
