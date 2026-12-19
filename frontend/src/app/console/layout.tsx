import type { ReactNode } from "react";

import { RoutedShell } from "@/components/layout/routed-shell";
import { UserMenu } from "@/components/layout/user-menu";
import { accessContext, CONSOLE_NAV, visibleNavItems } from "@/lib/navigation";
import { getPlatformAccess } from "@/lib/server/session";

/** Console da Plataforma: menu filtrado pelas permissões da equipe (perfis da plataforma). */
export default async function ConsoleLayout({ children }: { children: ReactNode }) {
  const access = await getPlatformAccess();
  return (
    <RoutedShell
      institutionName="Console da Plataforma"
      navItems={visibleNavItems(CONSOLE_NAV, accessContext(access.permissions))}
      headerEnd={<UserMenu displayName={access.display_name} accountHref="/console/conta" />}
    >
      {children}
    </RoutedShell>
  );
}
