"use client";

import { Download, RefreshCw } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { PlanChoice } from "@/components/portal/plan-choice";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { InlineAlert } from "@/components/ui/inline-alert";
import { StatusBadge } from "@/components/ui/status-badge";
import type { components } from "@/lib/api/schema";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { contractStatus, documentStatus, renewalSituation } from "@/lib/enrollment";
import { PORTAL_FINANCE } from "@/lib/finance";
import { formatDate } from "@/lib/format";
import { PORTAL_DATA } from "@/lib/my-data";
import { planHeadline } from "@/lib/portal";
import { ACCEPTED_FILES, browserDownloadUrl, MAX_UPLOAD_MB, uploadForm } from "@/lib/people";

type S = components["schemas"];
type Offer = S["PortalReEnrollment"];

/** O plano só vai quando a turma tem planos. */
type Choice = Pick<S["RenewalRequest"], "class_group_id"> &
  Partial<Pick<S["RenewalRequest"], "payment_plan_id" | "payment_plan_version">>;

const PATH = "enrollment/portal/re-enrollments";
const PLAN_CHANGED = ["payment_plan_changed", "validation_error"];

/** Rematrícula de um aluno no portal (HU-MAT-004, T-420 a T-424). */
export function ReEnrollmentCard({ offer }: { offer: Offer }) {
  const router = useRouter();
  const { run, pending, error } = useAction();
  const st = renewalSituation(offer.situation);

  async function request(choice: Choice) {
    const result = await run(() => bff("POST", PATH, { student_id: offer.student_id, ...choice }));
    // O Financeiro mudou o plano com a tela aberta: mostra os valores novos ao lado do aviso.
    if (!result.ok && PLAN_CHANGED.some((x) => x === result.error.code)) router.refresh();
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex flex-wrap items-center gap-2">
          {offer.student_name} <StatusBadge tone={st.tone}>{st.label}</StatusBadge>
        </CardTitle>
        <CardDescription>
          {offer.current_level_name} → {offer.period_name}
          {offer.enrollment ? "" : ` · prazo até ${formatDate(offer.closes_on)}`}
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        {error ? (
          <InlineAlert tone="danger" title="Não foi possível concluir">
            {error.detail}
          </InlineAlert>
        ) : null}
        {offer.situation === "blocked_debt" ? (
          <InlineAlert tone="warning" title="Há parcela vencida em aberto">
            Pague em{" "}
            <Link href={PORTAL_FINANCE} className="font-medium underline">
              Financeiro
            </Link>{" "}
            ou fale com a escola. Depois disso, a rematrícula é liberada.
          </InlineAlert>
        ) : null}
        {offer.situation === "no_class" ? (
          <p className="text-sm">
            Ainda não há turma aberta para a série seguinte. Fale com a secretaria.
          </p>
        ) : null}
        {offer.situation === "not_started" ? (
          <RequestForm
            offer={offer}
            pending={pending}
            onRequest={(choice) => void request(choice)}
          />
        ) : null}
        {offer.enrollment ? (
          <Progress enrollment={offer.enrollment} pending={pending} run={run} />
        ) : null}
      </CardContent>
    </Card>
  );
}

function RequestForm({
  offer,
  pending,
  onRequest,
}: {
  offer: Offer;
  pending: boolean;
  onRequest: (choice: Choice) => void;
}) {
  const [groupId, setGroupId] = useState("");
  const [planId, setPlanId] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const plans = offer.class_groups.find((g) => g.id === groupId)?.payment_plans ?? [];
  const plan = plans.length === 1 ? plans[0] : plans.find((p) => p.id === planId);
  return (
    <form
      className="flex flex-col gap-4"
      onSubmit={(event) => {
        event.preventDefault();
        onRequest({
          class_group_id: groupId,
          ...(plan ? { payment_plan_id: plan.id, payment_plan_version: plan.version } : {}),
        });
      }}
    >
      <fieldset className="flex flex-col gap-2">
        <legend className="mb-2 text-sm font-medium">Turma do próximo período</legend>
        {offer.class_groups.map((g) => (
          <label
            key={g.id}
            className="border-border hover:bg-surface-muted flex cursor-pointer items-center gap-3 rounded-md border p-3 text-sm"
          >
            <input
              type="radio"
              name={`group-${offer.student_id}`}
              value={g.id}
              checked={groupId === g.id}
              disabled={!g.has_seats}
              onChange={() => setGroupId(g.id)}
            />
            <span className="flex-1">
              <span className="font-medium">{g.name}</span>
              <span className="text-text-muted block text-xs">
                {g.level_name} · {g.shift_label}
              </span>
            </span>
            {g.has_seats ? null : <StatusBadge tone="danger">Sem vagas</StatusBadge>}
          </label>
        ))}
      </fieldset>
      {plans.length > 0 ? (
        <PlanChoice
          plans={plans}
          name={`plan-${offer.student_id}`}
          value={planId}
          onChange={setPlanId}
        />
      ) : null}
      <label className="flex items-start gap-2 text-sm">
        <input
          type="checkbox"
          className="mt-1"
          checked={confirmed}
          onChange={(e) => setConfirmed(e.target.checked)}
        />
        <span>
          Quero rematricular {offer.student_name}
          {plans.length > 0 ? " com este plano de pagamento" : ""}, e os dados cadastrais estão
          corretos.
        </span>
      </label>
      <p className="text-text-muted text-sm">
        Mudou de telefone, endereço ou documento?{" "}
        <Link
          href={PORTAL_DATA}
          className="text-link font-medium underline-offset-2 hover:underline"
        >
          Conferir meus dados
        </Link>
      </p>
      <div>
        <Button
          type="submit"
          loading={pending}
          disabled={!groupId || !confirmed || (plans.length > 0 && !plan)}
        >
          <RefreshCw aria-hidden="true" />
          Pedir rematrícula
        </Button>
        <p className="text-text-muted mt-2 text-sm">
          A vaga fica reservada. A escola confirma depois de conferir a série, os documentos e o
          contrato.
        </p>
      </div>
    </form>
  );
}

function contractText(status: string | null): string {
  if (status === null || ["refused", "expired", "failed", "cancelled"].includes(status)) {
    return "A secretaria vai preparar o contrato e avisar você.";
  }
  if (status === "signed") return "Contrato assinado.";
  if (status === "queued") return "O contrato está sendo enviado para o seu e-mail.";
  return "Contrato aguardando a sua assinatura. Siga as instruções enviadas pela escola.";
}

function Progress({
  enrollment: e,
  pending,
  run,
}: {
  enrollment: S["RenewalEnrollment"];
  pending: boolean;
  run: ReturnType<typeof useAction>["run"];
}) {
  const contract = e.contract_status ? contractStatus(e.contract_status) : null;
  const canOpen = e.contract_status === "sent" || e.contract_status === "signed";
  return (
    <div className="flex flex-col gap-4 text-sm">
      <p>
        Turma <strong>{e.class_group_name}</strong>.{" "}
        {e.status === "pending"
          ? "Vaga reservada, aguardando a confirmação da escola."
          : "Rematrícula confirmada."}
      </p>
      {e.payment_plan ? (
        <p>
          Plano de pagamento: <strong>{e.payment_plan.name}</strong>
          {e.status === "pending" && e.payment_plan.installments.length > 0
            ? `, ${planHeadline(e.payment_plan)}. As parcelas são geradas quando a escola confirmar.`
            : "."}
        </p>
      ) : null}
      {e.documents.length > 0 ? (
        <section aria-label="Documentos" className="flex flex-col gap-2">
          <h3 className="font-semibold">Documentos</h3>
          <ul className="divide-border flex flex-col divide-y">
            {e.documents.map((d) => {
              const st = documentStatus(d.status);
              const id = `renewal-doc-${e.id}-${d.requirement_id}`;
              return (
                <li key={d.requirement_id} className="flex flex-col gap-2 py-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <label htmlFor={d.can_send ? id : undefined}>
                      <span className="font-medium">{d.kind_label}</span>
                      <span className="text-text-muted block text-xs">{d.person_name}</span>
                    </label>
                    <StatusBadge tone={st.tone}>{st.label}</StatusBadge>
                  </div>
                  {d.can_send ? (
                    <input
                      id={id}
                      type="file"
                      accept={ACCEPTED_FILES}
                      className="file:bg-secondary-container file:text-on-secondary-container w-full text-sm file:mr-3 file:rounded-full file:border-0 file:px-4 file:py-2"
                      disabled={pending}
                      onChange={(event) => {
                        const file = event.currentTarget.files?.[0];
                        event.currentTarget.value = "";
                        if (!file) return;
                        const form = new FormData();
                        form.set("file", file);
                        void run(() =>
                          uploadForm("POST", `${PATH}/${e.id}/documents/${d.requirement_id}`, form),
                        );
                      }}
                    />
                  ) : null}
                </li>
              );
            })}
          </ul>
          <p className="text-text-muted text-xs">
            PDF, JPEG, PNG ou WebP, com até {MAX_UPLOAD_MB} MB.
          </p>
        </section>
      ) : null}
      {e.contract_required ? (
        <section aria-label="Contrato" className="flex flex-col items-start gap-2">
          <h3 className="flex items-center gap-2 font-semibold">
            Contrato
            {contract ? <StatusBadge tone={contract.tone}>{contract.label}</StatusBadge> : null}
          </h3>
          <p>{contractText(e.contract_status)}</p>
          {canOpen ? (
            <Button
              variant="secondary"
              disabled={pending}
              onClick={async () => {
                const result = await run<S["ContractDownload"]>(
                  () => bff("POST", `${PATH}/${e.id}/contract`),
                  { refresh: false },
                );
                if (result.ok)
                  window.open(browserDownloadUrl(result.data.url), "_blank", "noopener");
              }}
            >
              <Download aria-hidden="true" />
              Abrir contrato
            </Button>
          ) : null}
        </section>
      ) : null}
    </div>
  );
}
