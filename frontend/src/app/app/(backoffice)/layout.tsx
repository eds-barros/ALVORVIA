import { redirect } from "next/navigation";
import type { ReactNode } from "react";

import { GlobalSearch } from "@/components/layout/global-search";
import { NotificationBell } from "@/components/layout/notification-bell";
import { RoutedShell } from "@/components/layout/routed-shell";
import { SupportBanner } from "@/components/layout/support-banner";
import { UserMenu } from "@/components/layout/user-menu";
import { BrandMenu } from "@/components/theme/brand-menu";
import { accessContext, BACKOFFICE_NAV, isPortalOnly, visibleNavItems } from "@/lib/navigation";
import { getBrandColor, getLogoUrl } from "@/lib/server/branding";
import { serverApiGet } from "@/lib/server/api";
import { getTenantAccess } from "@/lib/server/session";

/** Backoffice da instituição: menu filtrado por módulos e permissões (DT-16). */
export default async function BackofficeLayout({ children }: { children: ReactNode }) {
  const [access, brandColor, logoUrl] = await Promise.all([
    getTenantAccess(),
    getBrandColor(),
    getLogoUrl(),
  ]);
  if (isPortalOnly(access.roles)) redirect("/portal");
  // O Administrador tem a permissão do professor só para poder concedê-la (RN-IAM-006).
  const hidesTeaching = access.roles.includes("admin") && !access.roles.includes("teacher");
  const items = visibleNavItems(
    BACKOFFICE_NAV,
    accessContext(access.permissions, access.modules),
  ).filter((item) => !(hidesTeaching && item.id === "teacher"));
  const inbox = access.modules.includes("communication")
    ? await serverApiGet<{ unread: number }>("communication/inbox/summary/")
    : null;
  return (
    <RoutedShell
      institutionName={access.tenant.display_name}
      logoUrl={logoUrl}
      navItems={items}
      headerTools={
        <>
          <GlobalSearch pages={items} />
          {inbox ? (
            <NotificationBell unreadAnnouncements={inbox.ok ? inbox.data.unread : 0} />
          ) : null}
          {access.permissions.includes("institution.parameter.manage") ? (
            <BrandMenu current={brandColor} logoUrl={logoUrl} />
          ) : null}
        </>
      }
      headerEnd={<UserMenu displayName={access.display_name} accountHref="/app/conta" />}
    >
      {access.context === "support" ? <SupportBanner /> : null}
      {children}
    </RoutedShell>
  );
}
