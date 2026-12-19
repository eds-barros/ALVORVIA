import type { ReactNode } from "react";

import { RoutedShell } from "@/components/layout/routed-shell";
import { SupportBanner } from "@/components/layout/support-banner";
import { UserMenu } from "@/components/layout/user-menu";
import { accessContext, BACKOFFICE_NAV, visibleNavItems } from "@/lib/navigation";
import { getTenantAccess } from "@/lib/server/session";

/** Backoffice da instituição: menu filtrado por módulos e permissões (DT-16). */
export default async function BackofficeLayout({ children }: { children: ReactNode }) {
  const access = await getTenantAccess();
  return (
    <RoutedShell
      institutionName={access.tenant.display_name}
      navItems={visibleNavItems(BACKOFFICE_NAV, accessContext(access.permissions, access.modules))}
      headerEnd={<UserMenu displayName={access.display_name} accountHref="/app/conta" />}
    >
      {access.context === "support" ? <SupportBanner /> : null}
      {children}
    </RoutedShell>
  );
}
