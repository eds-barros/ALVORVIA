import type { Metadata } from "next";

import { PageHeader } from "@/components/layout/page-header";
import { BellSchedules } from "@/components/scheduling/bell-schedules";
import type { components } from "@/lib/api/schema";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";
import { TIMETABLES, type BellSchedule } from "@/lib/timetable";

export const metadata: Metadata = { title: "Horários de aula" };

/** Início e fim das aulas, por unidade: a base dos quadros. */
export default async function BellSchedulesPage() {
  const access = await getTenantAccess();
  requireModule(access, "academic");
  requirePermission(access, "scheduling.timetable.view");
  const [items, units] = await Promise.all([
    loadOrRedirect<BellSchedule[]>("scheduling/bell-schedules/"),
    loadOrRedirect<components["schemas"]["UnitOption"][]>("institution/units/options/"),
  ]);
  return (
    <>
      <PageHeader
        title="Horários de aula"
        description="Início e fim de cada aula, por unidade e turno. O quadro das turmas usa estes horários."
        breadcrumbs={[
          { label: "Quadro de horários", href: TIMETABLES },
          { label: "Horários de aula" },
        ]}
      />
      <BellSchedules
        items={items}
        units={units}
        canManage={access.permissions.includes("scheduling.timetable.manage")}
      />
    </>
  );
}
