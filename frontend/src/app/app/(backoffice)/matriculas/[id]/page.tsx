import type { Metadata } from "next";

import { EnrollmentActions } from "@/components/enrollment/enrollment-actions";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { InlineAlert } from "@/components/ui/inline-alert";
import { StatusBadge } from "@/components/ui/status-badge";
import type { components } from "@/lib/api/schema";
import { enrollmentKind, enrollmentStatus } from "@/lib/enrollment";
import { formatDateTime } from "@/lib/format";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Matrícula" };

type Enrollment = components["schemas"]["Enrollment"];

function Item({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-text-muted text-xs">{label}</dt>
      <dd className="text-text text-sm">{children}</dd>
    </div>
  );
}

/** Detalhe da matrícula com efetivação e cancelamento (HU-MAT-002). */
export default async function EnrollmentPage({ params }: { params: Promise<{ id: string }> }) {
  const [access, { id }] = await Promise.all([getTenantAccess(), params]);
  requireModule(access, "enrollment");
  requirePermission(access, "enrollment.enrollment.view");
  const e = await loadOrRedirect<Enrollment>(`enrollment/enrollments/${id}/`);
  const st = enrollmentStatus(e.status);
  const canManage = access.permissions.includes("enrollment.enrollment.manage");

  return (
    <>
      <PageHeader
        title={e.student_name}
        description={`${enrollmentKind(e.kind)} · ${e.class_group_name} · ${e.period_name}`}
        actions={
          canManage && e.status === "pending" ? (
            <EnrollmentActions id={e.id} studentName={e.student_name} />
          ) : undefined
        }
      />
      <div className="flex flex-col gap-4">
        {e.status === "pending" ? (
          <InlineAlert tone="info" title="Matrícula pendente">
            A vaga está reservada. Ao efetivar, o aluno passa a ativo e entra nas turmas-disciplina.
          </InlineAlert>
        ) : null}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              Dados da matrícula <StatusBadge tone={st.tone}>{st.label}</StatusBadge>
            </CardTitle>
          </CardHeader>
          <CardContent>
            <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <Item label="Aluno">
                {e.student_name}{" "}
                <span className="font-mono text-xs">RA {e.registration_number}</span>
              </Item>
              <Item label="Unidade">{e.unit_name}</Item>
              <Item label="Período letivo">{e.period_name}</Item>
              <Item label="Turma">{e.class_group_name || "—"}</Item>
              <Item label="Responsável financeiro">{e.financial_guardian_name}</Item>
              <Item label="Turmas-disciplina">{e.sections_total}</Item>
              <Item label="Registrada em">{formatDateTime(e.created_at)}</Item>
              <Item label="Efetivada em">{formatDateTime(e.confirmed_at)}</Item>
              {e.cancelled_at ? (
                <Item label="Cancelada em">{formatDateTime(e.cancelled_at)}</Item>
              ) : null}
              {e.cancel_reason ? (
                <Item label="Motivo do cancelamento">{e.cancel_reason}</Item>
              ) : null}
              {e.over_capacity ? (
                <Item label="Vaga excedente">{e.over_capacity_reason}</Item>
              ) : null}
              {e.notes ? <Item label="Observações">{e.notes}</Item> : null}
            </dl>
          </CardContent>
        </Card>
      </div>
    </>
  );
}
