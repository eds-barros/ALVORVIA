import { redirect } from "next/navigation";
import type { ReactNode } from "react";

import { RoutedShell } from "@/components/layout/routed-shell";
import { SupportBanner } from "@/components/layout/support-banner";
import { UserMenu } from "@/components/layout/user-menu";
import { BrandMenu } from "@/components/theme/brand-menu";
import { accessContext, BACKOFFICE_NAV, isPortalOnly, visibleNavItems } from "@/lib/navigation";
import { getBrandColor } from "@/lib/server/branding";
import { getTenantAccess } from "@/lib/server/session";

/** Backoffice da instituição: menu filtrado por módulos e permissões (DT-16). */
export default async function BackofficeLayout({ children }: { children: ReactNode }) {
  const [access, brandColor] = await Promise.all([getTenantAccess(), getBrandColor()]);
  if (isPortalOnly(access.roles)) redirect("/portal");
  // O Administrador tem a permissão do professor só para poder concedê-la (RN-IAM-006).
  const hidesTeaching = access.roles.includes("admin") && !access.roles.includes("teacher");
  const items = visibleNavItems(BACKOFFICE_NAV, accessContext(access.permissions, access.modules));
  return (
    <RoutedShell
      institutionName={access.tenant.display_name}
      navItems={items.filter((item) => !(hidesTeaching && item.id === "teacher"))}
      headerTools={
        access.permissions.includes("institution.parameter.manage") ? (
          <BrandMenu current={brandColor} />
        ) : null
      }
      headerEnd={<UserMenu displayName={access.display_name} accountHref="/app/conta" />}
    >
      {access.context === "support" ? <SupportBanner /> : null}
      {children}
    </RoutedShell>
  );
}
