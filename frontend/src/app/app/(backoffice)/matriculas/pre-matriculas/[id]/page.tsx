import type { Metadata } from "next";
import Link from "next/link";

import {
  PreEnrollmentDocuments,
  PreEnrollmentReview,
} from "@/components/enrollment/pre-enrollment-review";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { StatusBadge } from "@/components/ui/status-badge";
import type { components } from "@/lib/api/schema";
import { preEnrollmentStatus, RELATIONSHIPS, SHIFTS } from "@/lib/enrollment";
import { formatDate, formatDateTime } from "@/lib/format";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Pré-matrícula" };

type Detail = components["schemas"]["PreEnrollmentDetail"];

function Item({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-text-muted text-xs">{label}</dt>
      <dd className="text-sm break-words">{children}</dd>
    </div>
  );
}

/** Análise de uma pré-matrícula (HU-MAT-001). */
export default async function PreEnrollmentPage({ params }: { params: Promise<{ id: string }> }) {
  const [access, { id }] = await Promise.all([getTenantAccess(), params]);
  requireModule(access, "enrollment");
  requirePermission(access, "enrollment.enrollment.manage");
  const item = await loadOrRedirect<Detail>(`enrollment/pre-enrollments/${id}/`);
  const st = preEnrollmentStatus(item.status);
  return (
    <>
      <PageHeader
        title={item.student_name}
        description={`Pré-matrícula ${item.protocol} · ${item.level_name} · ${item.period_name}`}
      />
      <div className="flex flex-col gap-4">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              Dados declarados <StatusBadge tone={st.tone}>{st.label}</StatusBadge>
            </CardTitle>
          </CardHeader>
          <CardContent>
            <dl className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              <Item label="Nascimento do aluno">{formatDate(item.student_birth_date)}</Item>
              <Item label="CPF do aluno">{item.student_cpf || "Não informado"}</Item>
              <Item label="Unidade">{item.unit_name}</Item>
              <Item label="Turno de preferência">
                {SHIFTS[item.preferred_shift] ?? "Sem preferência"}
              </Item>
              <Item label="Responsável">
                {item.guardian_name} ({RELATIONSHIPS[item.relationship]})
              </Item>
              <Item label="CPF do responsável">{item.guardian_cpf}</Item>
              <Item label="Celular">{item.guardian_phone}</Item>
              <Item label="E-mail">{item.guardian_email}</Item>
              <Item label="Enviada em">{formatDateTime(item.submitted_at)}</Item>
              {item.rejection_reason ? (
                <Item label="Motivo da recusa">{item.rejection_reason}</Item>
              ) : null}
              {item.enrollment_id ? (
                <Item label="Matrícula">
                  <Link
                    href={`/app/matriculas/${item.enrollment_id}`}
                    className="text-link underline-offset-2 hover:underline"
                  >
                    Abrir matrícula
                  </Link>
                </Item>
              ) : null}
            </dl>
          </CardContent>
        </Card>
        {item.status !== "converted" ? (
          <Card>
            <CardHeader>
              <CardTitle>Documentos</CardTitle>
            </CardHeader>
            <CardContent>
              <PreEnrollmentDocuments id={item.id} documents={item.documents} />
            </CardContent>
          </Card>
        ) : null}
        {item.status === "submitted" ? (
          <Card>
            <CardHeader>
              <CardTitle>Análise</CardTitle>
            </CardHeader>
            <CardContent>
              <PreEnrollmentReview
                item={item}
                canOverride={access.permissions.includes("enrollment.capacity.override")}
              />
            </CardContent>
          </Card>
        ) : null}
      </div>
    </>
  );
}
