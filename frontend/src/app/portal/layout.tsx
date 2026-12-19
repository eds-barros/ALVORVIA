import type { ReactNode } from "react";

import { RoutedShell } from "@/components/layout/routed-shell";
import { UserMenu } from "@/components/layout/user-menu";
import { accessContext, PORTAL_NAV, visibleNavItems } from "@/lib/navigation";
import { getTenantAccess } from "@/lib/server/session";

/** Portal do aluno e do responsável. O shell PWA completo (ADR-0019) é entregue no ciclo C3. */
export default async function PortalLayout({ children }: { children: ReactNode }) {
  const access = await getTenantAccess();
  return (
    <RoutedShell
      institutionName={access.tenant.display_name}
      navItems={visibleNavItems(PORTAL_NAV, accessContext(access.permissions, access.modules))}
      navigation="bottom"
      headerEnd={<UserMenu displayName={access.display_name} />}
    >
      {children}
    </RoutedShell>
  );
}
