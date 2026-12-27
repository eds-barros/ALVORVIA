import "server-only";

import { LoadingRegion, Skeleton } from "@/components/ui/skeleton";
import type { components } from "@/lib/api/schema";
import { serverApiGet } from "@/lib/server/api";

import { AttendanceChart, PerformanceChart, RevenueChart } from "./charts";
import { RecentEnrollments } from "./recent-enrollments";

type S = components["schemas"];

export interface ChartsAccess {
  academic: boolean;
  finance: boolean;
  enrollment: boolean;
}

/** Gráficos do painel. Carregam depois do restante da página, que não espera por eles. */
export async function ChartsSection({ academic, finance, enrollment }: ChartsAccess) {
  const [charts, months, recent] = await Promise.all([
    academic ? serverApiGet<S["AcademicCharts"]>("academic/charts/") : null,
    finance ? serverApiGet<S["FinanceMonth"][]>("finance/monthly/") : null,
    enrollment
      ? serverApiGet<{ results: S["Enrollment"][] }>("enrollment/enrollments/?page_size=5")
      : null,
  ]);
  const failed = [charts, months, recent].some((r) => r && !r.ok);
  return (
    <section aria-label="Gráficos" className="flex flex-col gap-2">
      <div className="grid gap-6 lg:grid-cols-2 min-[112.5rem]:grid-cols-4">
        {charts?.ok && <PerformanceChart data={charts.data.performance} />}
        {months?.ok && <RevenueChart rows={months.data} />}
        {charts?.ok && <AttendanceChart data={charts.data.attendance} />}
        {recent?.ok && <RecentEnrollments rows={recent.data.results} />}
      </div>
      {failed && (
        <p role="status" className="text-text-muted text-xs">
          Alguns gráficos não carregaram. Atualize a página para tentar de novo.
        </p>
      )}
    </section>
  );
}

export function ChartsLoading() {
  return (
    <LoadingRegion label="Carregando os gráficos">
      <div className="grid gap-6 lg:grid-cols-2 min-[112.5rem]:grid-cols-4">
        <Skeleton className="h-72" />
        <Skeleton className="h-72" />
      </div>
    </LoadingRegion>
  );
}
