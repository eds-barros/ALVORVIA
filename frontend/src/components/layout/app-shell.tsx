"use client";

import { PanelLeftClose, PanelLeftOpen } from "lucide-react";
import * as React from "react";
import { useEffect, useRef, useState } from "react";

import type { NavItem } from "@/lib/navigation";
import { cn } from "@/lib/utils";

import { ThemeToggle } from "@/components/theme/theme-toggle";
import { SchoolLogo } from "@/components/theme/school-logo";

import { BottomNav } from "./bottom-nav";
import { MobileNav } from "./mobile-nav";
import { SchoolMark } from "./school-mark";
import { SidebarNav } from "./sidebar-nav";
import { SkipLink } from "./skip-link";

export interface AppShellProps {
  /** Nome da instituição exibido no cabeçalho (a marca fica só no cabeçalho no backoffice, §3.1). */
  institutionName: string;
  /** Logotipo da escola, antes do nome. */
  logoUrl?: string | null;
  navItems: readonly NavItem[];
  pathname: string;
  /**
   * - "sidebar": backoffice e console (gaveta no celular);
   * - "bottom": portal (barra inferior);
   * - "responsive": área do professor (barra lateral no desktop e inferior no celular).
   */
  navigation?: "sidebar" | "bottom" | "responsive";
  /** Ferramentas ao lado do seletor de tema (ex.: cor da escola, para quem administra). */
  headerTools?: React.ReactNode;
  headerEnd?: React.ReactNode;
  /** Seletores de contexto (unidade e período), sempre visíveis (princípio P3). */
  contextBar?: React.ReactNode;
  children: React.ReactNode;
}

export function AppShell({
  institutionName,
  logoUrl,
  navItems,
  pathname,
  navigation = "sidebar",
  headerTools,
  headerEnd,
  contextBar,
  children,
}: AppShellProps) {
  const [collapsed, setCollapsed] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);
  // O menu rola sozinho: ao abrir uma tela, o item dela precisa estar à vista.
  useEffect(() => {
    const menu = menuRef.current;
    const item = menu?.querySelector('[aria-current="page"]');
    if (!menu || !item) return;
    const box = menu.getBoundingClientRect();
    const row = item.getBoundingClientRect();
    if (row.top < box.top || row.bottom > box.bottom) {
      menu.scrollTop += row.top - box.top - (box.height - row.height) / 2;
    }
  }, [pathname]);
  const withSidebar = navigation !== "bottom";
  const withBottomNav = navigation !== "sidebar";

  return (
    <div className="bg-frame flex min-h-dvh">
      <SkipLink />
      {withSidebar ? (
        <aside
          id="menu-lateral"
          data-theme="dark"
          className={cn(
            "bg-surface text-text sticky top-0 hidden h-dvh shrink-0 flex-col md:flex",
            collapsed ? "w-20" : "w-60",
          )}
        >
          <SchoolMark name={institutionName} logoUrl={logoUrl} collapsed={collapsed} />
          <div
            ref={menuRef}
            className="min-h-0 flex-1 [scrollbar-width:thin] [scrollbar-color:var(--md-outline)_transparent] overflow-y-auto overscroll-contain p-3 pt-1"
          >
            <SidebarNav items={navItems} pathname={pathname} collapsed={collapsed} />
          </div>
        </aside>
      ) : null}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="bg-frame text-text sticky top-0 z-30 flex h-16 items-center gap-2 px-3 md:px-5">
          {navigation === "sidebar" ? (
            <MobileNav
              items={navItems}
              pathname={pathname}
              institutionName={institutionName}
              logoUrl={logoUrl}
            />
          ) : null}
          {withSidebar ? (
            <button
              type="button"
              onClick={() => setCollapsed((value) => !value)}
              aria-expanded={!collapsed}
              aria-controls="menu-lateral"
              aria-label={collapsed ? "Expandir menu" : "Recolher menu"}
              className="state-layer hidden size-10 items-center justify-center rounded-full md:inline-flex"
            >
              {collapsed ? (
                <PanelLeftOpen className="size-5" aria-hidden="true" />
              ) : (
                <PanelLeftClose className="size-5" aria-hidden="true" />
              )}
            </button>
          ) : null}
          {logoUrl ? (
            <SchoolLogo
              src={logoUrl}
              // Com menu lateral, o logotipo fica no topo dele; no celular do backoffice, na gaveta.
              className={cn(
                "h-9 max-w-28 shrink-0 p-1",
                withSidebar && "md:hidden",
                navigation === "sidebar" && "max-sm:hidden",
              )}
            />
          ) : null}
          <p
            className={cn(
              "truncate pl-1 text-lg",
              // Sem logotipo, o topo do menu aberto já mostra o nome.
              withSidebar && !logoUrl && !collapsed && "md:hidden",
            )}
          >
            {institutionName}
          </p>
          <div className="ml-auto flex shrink-0 items-center gap-1">
            {headerTools}
            <ThemeToggle />
            {headerEnd}
          </div>
        </header>
        {contextBar ? <div className="px-4 pb-3 md:px-6">{contextBar}</div> : null}
        <main
          id="conteudo"
          tabIndex={-1}
          className={cn(
            "bg-bg min-w-0 flex-1 rounded-t-xl p-4 md:p-6",
            withSidebar && "md:mx-4 md:mb-4 md:rounded-xl",
            withBottomNav && "pb-24",
            navigation === "responsive" && "md:pb-6",
          )}
        >
          {navigation === "bottom" ? <div className="mx-auto max-w-4xl">{children}</div> : children}
        </main>
      </div>
      {withBottomNav ? (
        <BottomNav
          items={navItems}
          pathname={pathname}
          className={navigation === "responsive" ? "md:hidden" : undefined}
        />
      ) : null}
    </div>
  );
}
