import { cookies } from "next/headers";
import type { ReactNode } from "react";

import { RoutedShell } from "@/components/layout/routed-shell";
import { UserMenu } from "@/components/layout/user-menu";
import { OfflineBanner, ServiceWorkerRegistrar } from "@/components/portal/pwa";
import { InstitutionSwitcher, StudentSwitcher } from "@/components/portal/switchers";
import { accessContext, PORTAL_NAV, visibleNavItems } from "@/lib/navigation";
import { selectedStudent, STUDENT_COOKIE, type PortalContext } from "@/lib/portal";
import { getLogoUrl } from "@/lib/server/branding";
import { getTenantAccess, loadOrRedirect, requireModule } from "@/lib/server/session";

/** Portal do aluno e do responsável: PWA com seletor de aluno e de instituição (RF-POR-001, ADR-0019). */
export default async function PortalLayout({ children }: { children: ReactNode }) {
  const access = await getTenantAccess();
  requireModule(access, "portal");
  const [context, jar, logoUrl] = await Promise.all([
    loadOrRedirect<PortalContext>("portal/context/"),
    cookies(),
    getLogoUrl(),
  ]);
  const student = selectedStudent(context.students, jar.get(STUDENT_COOKIE)?.value);
  // Só quem paga a matrícula de algum aluno vê a área financeira (HU-POR-002).
  const isPayer = context.students.some((s) => s.is_payer);
  const navItems = visibleNavItems(
    PORTAL_NAV,
    accessContext(access.permissions, access.modules),
  ).filter((item) => item.id !== "finance" || isPayer);
  return (
    <RoutedShell
      institutionName={access.tenant.display_name}
      logoUrl={logoUrl}
      navItems={navItems}
      navigation="bottom"
      headerEnd={<UserMenu displayName={access.display_name} />}
      contextBar={
        <div className="flex flex-wrap items-center justify-between gap-2">
          <StudentSwitcher students={context.students} selectedId={student?.id ?? null} />
          <InstitutionSwitcher institutions={context.institutions} />
        </div>
      }
    >
      <ServiceWorkerRegistrar />
      <OfflineBanner />
      {children}
    </RoutedShell>
  );
}
