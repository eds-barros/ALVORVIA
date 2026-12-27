import { ChevronRight } from "lucide-react";
import Link from "next/link";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { StatusBadge } from "@/components/ui/status-badge";
import type { components } from "@/lib/api/schema";
import { enrollmentStatus } from "@/lib/enrollment";
import { formatDate } from "@/lib/format";

/** Matrículas mais recentes, em qualquer situação. */
export function RecentEnrollments({ rows }: { rows: components["schemas"]["Enrollment"][] }) {
  return (
    <Card className="flex flex-col">
      <CardHeader>
        <CardTitle>Últimas matrículas</CardTitle>
        <CardDescription>As mais recentes, em qualquer situação.</CardDescription>
      </CardHeader>
      <CardContent className="flex flex-1 flex-col gap-4">
        {rows.length === 0 ? (
          <p className="text-text-muted flex-1 text-sm">Nenhuma matrícula registrada.</p>
        ) : (
          <ul className="divide-border flex-1 divide-y">
            {rows.map((row) => {
              const status = enrollmentStatus(row.status);
              return (
                <li key={row.id} className="flex items-center gap-3 py-2.5">
                  <div className="min-w-0 flex-1">
                    <Link
                      href={`/app/matriculas/${row.id}`}
                      className="text-link font-medium hover:underline"
                    >
                      {row.student_name}
                    </Link>
                    <p className="text-text-muted text-xs">
                      {[row.class_group_name, formatDate(row.created_at)]
                        .filter(Boolean)
                        .join(", ")}
                    </p>
                  </div>
                  <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
                </li>
              );
            })}
          </ul>
        )}
        <Link
          href="/app/matriculas"
          className="text-link inline-flex items-center gap-1 self-start text-sm font-medium hover:underline"
        >
          Ver matrículas
          <ChevronRight aria-hidden className="size-4" />
        </Link>
      </CardContent>
    </Card>
  );
}
