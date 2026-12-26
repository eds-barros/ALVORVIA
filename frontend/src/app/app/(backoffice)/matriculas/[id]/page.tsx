import type { Metadata } from "next";

import { EnrollmentActions } from "@/components/enrollment/enrollment-actions";
import { ContractPanel } from "@/components/enrollment/contract-panel";
import { DocumentsChecklist } from "@/components/enrollment/documents-checklist";
import { MovementDialog, MovementHistory } from "@/components/enrollment/movements";
import { DiscountDialog, DiscountList } from "@/components/finance/discounts";
import { InstallmentTable } from "@/components/finance/installment-table";
import { PageHeader } from "@/components/layout/page-header";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { InlineAlert } from "@/components/ui/inline-alert";
import { StatusBadge } from "@/components/ui/status-badge";
import type { components } from "@/lib/api/schema";
import { enrollmentKind, enrollmentStatus } from "@/lib/enrollment";
import type { EnrollmentFinance } from "@/lib/finance";
import { formatDateTime } from "@/lib/format";
import {
  getTenantAccess,
  loadOrRedirect,
  requireModule,
  requirePermission,
} from "@/lib/server/session";

export const metadata: Metadata = { title: "Matrícula" };

type Enrollment = components["schemas"]["Enrollment"];
type Requirements = components["schemas"]["Requirements"];
type Movements = components["schemas"]["EnrollmentMovements"];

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
  const showFinance =
    access.modules.includes("finance") && access.permissions.includes("finance.installment.view");
  const [e, req, moves] = await Promise.all([
    loadOrRedirect<Enrollment>(`enrollment/enrollments/${id}/`),
    loadOrRedirect<Requirements>(`enrollment/enrollments/${id}/requirements/`),
    loadOrRedirect<Movements>(`enrollment/enrollments/${id}/movements/`),
  ]);
  const finance = showFinance
    ? await loadOrRedirect<EnrollmentFinance>(`finance/enrollments/${id}/`)
    : null;
  const st = enrollmentStatus(e.status);
  const isPending = e.status === "pending";
  const canManage = access.permissions.includes("enrollment.enrollment.manage");

  return (
    <>
      <PageHeader
        title={e.student_name}
        description={`${enrollmentKind(e.kind)} · ${e.class_group_name} · ${e.period_name}`}
        actions={
          canManage && isPending ? (
            <EnrollmentActions
              id={e.id}
              studentName={e.student_name}
              blocked={req.pending.length > 0}
            />
          ) : canManage && moves.allowed_kinds.length > 0 ? (
            <MovementDialog
              enrollmentId={e.id}
              allowed={moves.allowed_kinds}
              others={moves.other_enrollments}
              canOverride={access.permissions.includes("enrollment.capacity.override")}
            />
          ) : undefined
        }
      />
      <div className="flex flex-col gap-4">
        {isPending ? (
          req.pending.length > 0 ? (
            <InlineAlert tone="warning" title="Falta para efetivar">
              {req.pending.join(" · ")}. A vaga continua reservada.
            </InlineAlert>
          ) : (
            <InlineAlert tone="info" title="Pronta para efetivar">
              A vaga está reservada. Ao efetivar, o aluno passa a ativo e entra nas
              turmas-disciplina.
            </InlineAlert>
          )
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
              {e.payment_plan_name ? (
                <Item label="Plano de pagamento">{e.payment_plan_name}</Item>
              ) : null}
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
        {moves.movements.length > 0 ? (
          <Card>
            <CardHeader>
              <CardTitle>Movimentações</CardTitle>
            </CardHeader>
            <CardContent>
              <MovementHistory items={moves.movements} canManage={canManage} />
            </CardContent>
          </Card>
        ) : null}
        {finance && (finance.can_grant || finance.discounts.length > 0) ? (
          <Card>
            <CardHeader className="flex-row flex-wrap items-center justify-between gap-3">
              <CardTitle>Bolsas e descontos</CardTitle>
              {finance.can_grant ? (
                <DiscountDialog
                  enrollmentId={e.id}
                  types={finance.discount_types}
                  limit={finance.approval_limit}
                />
              ) : null}
            </CardHeader>
            <CardContent>
              {finance.discounts.length > 0 ? (
                <DiscountList items={finance.discounts} />
              ) : (
                <p className="text-text-muted text-sm">Nenhum desconto nesta matrícula.</p>
              )}
            </CardContent>
          </Card>
        ) : null}
        {finance && e.confirmed_at ? (
          <Card>
            <CardHeader>
              <CardTitle>Parcelas</CardTitle>
            </CardHeader>
            <CardContent>
              {finance.installments.length > 0 ? (
                <>
                  <p className="text-text-muted mb-3 text-sm">
                    {finance.plan_name} · Responsável financeiro: {finance.payer_name}
                  </p>
                  <InstallmentTable items={finance.installments} />
                </>
              ) : (
                <p className="text-text-muted text-sm">Esta matrícula não tem parcelas geradas.</p>
              )}
            </CardContent>
          </Card>
        ) : null}
        {req.documents.length > 0 || isPending ? (
          <Card>
            <CardHeader>
              <CardTitle>Documentos exigidos</CardTitle>
            </CardHeader>
            <CardContent>
              <DocumentsChecklist
                enrollmentId={e.id}
                documents={req.documents}
                required={req.documents_required}
                canWaive={isPending && access.permissions.includes("enrollment.document.waive")}
                canOpenPerson={access.permissions.includes("people.person.view")}
              />
            </CardContent>
          </Card>
        ) : null}
        {req.contracts.length > 0 || isPending ? (
          <Card>
            <CardHeader>
              <CardTitle>Contrato</CardTitle>
            </CardHeader>
            <CardContent>
              <ContractPanel
                enrollmentId={e.id}
                requirements={req}
                editable={canManage && isPending}
                canDownload={canManage}
              />
            </CardContent>
          </Card>
        ) : null}
      </div>
    </>
  );
}
