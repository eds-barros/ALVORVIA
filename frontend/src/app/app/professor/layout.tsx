import type { ReactNode } from "react";

import { RoutedShell } from "@/components/layout/routed-shell";
import { UserMenu } from "@/components/layout/user-menu";
import { accessContext, TEACHER_NAV, visibleNavItems } from "@/lib/navigation";
import { getLogoUrl } from "@/lib/server/branding";
import { getTenantAccess } from "@/lib/server/session";

export default async function TeacherLayout({ children }: { children: ReactNode }) {
  const [access, logoUrl] = await Promise.all([getTenantAccess(), getLogoUrl()]);
  return (
    <RoutedShell
      institutionName={access.tenant.display_name}
      logoUrl={logoUrl}
      navItems={visibleNavItems(TEACHER_NAV, accessContext(access.permissions, access.modules))}
      navigation="responsive"
      headerEnd={<UserMenu displayName={access.display_name} accountHref="/app/conta" />}
    >
      {children}
    </RoutedShell>
  );
}
