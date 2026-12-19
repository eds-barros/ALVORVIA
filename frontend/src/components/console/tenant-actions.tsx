"use client";

import { useState, type FormEvent } from "react";

import { optionalError } from "@/components/access/invite-user-dialog";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";

type Target = "active" | "suspended" | "cancelled";

const ALLOWED: Readonly<Record<string, readonly Target[]>> = {
  onboarding: ["active", "cancelled"],
  active: ["suspended", "cancelled"],
  suspended: ["active", "cancelled"],
};

const COPY: Record<Target, { button: string; title: string; consequence: string }> = {
  active: {
    button: "Ativar",
    title: "Ativar a instituição?",
    consequence: "Todos os usuários com vínculo ativo voltam a entrar normalmente.",
  },
  suspended: {
    button: "Suspender",
    title: "Suspender a instituição?",
    consequence:
      "A instituição fica somente leitura e só o administrador entra (RN-PLT-004). A suspensão pode ser revertida.",
  },
  cancelled: {
    button: "Cancelar contrato",
    title: "Cancelar a instituição?",
    consequence:
      "Ninguém mais entra. Os dados ficam retidos até a data informada e depois são eliminados. Não pode ser desfeito.",
  },
};

/** Mudança de situação com justificativa obrigatória (registrada na auditoria). */
export function TenantStatusActions({ tenantId, status }: { tenantId: string; status: string }) {
  const [target, setTarget] = useState<Target | null>(null);
  const { run, pending, error, setError } = useAction();
  const options = ALLOWED[status] ?? [];

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!target) return;
    const data = new FormData(event.currentTarget);
    const retention = String(data.get("data_retention_until") ?? "");
    const result = await run(() =>
      bff("POST", `platform/tenants/${tenantId}/status`, {
        status: target,
        reason: String(data.get("reason") ?? "").trim(),
        ...(retention ? { data_retention_until: retention } : {}),
      }),
    );
    if (result.ok) setTarget(null);
  }

  if (options.length === 0) return null;

  return (
    <>
      <div className="flex flex-wrap gap-2">
        {options.map((option) => (
          <Button
            key={option}
            variant={
              option === "active" ? "primary" : option === "cancelled" ? "danger" : "secondary"
            }
            onClick={() => {
              setError(null);
              setTarget(option);
            }}
          >
            {COPY[option].button}
          </Button>
        ))}
      </div>
      <Dialog open={target !== null} onOpenChange={(open) => (open ? null : setTarget(null))}>
        {target ? (
          <DialogContent role="alertdialog">
            <DialogTitle>{COPY[target].title}</DialogTitle>
            <DialogDescription>{COPY[target].consequence}</DialogDescription>
            <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
              {error && Object.keys(error.fieldErrors).length === 0 ? (
                <InlineAlert tone="danger" title="Não foi possível alterar">
                  {error.detail}
                </InlineAlert>
              ) : null}
              <Field
                id="status-reason"
                label="Justificativa"
                {...optionalError(error?.fieldErrors.reason)}
              >
                {(control) => <Input {...control} name="reason" maxLength={500} />}
              </Field>
              {target === "cancelled" ? (
                <Field
                  id="status-retention"
                  label="Reter os dados até"
                  hint="Prazo contratual de retenção (A VALIDAR com o jurídico)."
                  {...optionalError(error?.fieldErrors.data_retention_until)}
                >
                  {(control) => <Input {...control} name="data_retention_until" type="date" />}
                </Field>
              ) : null}
              <div className="flex justify-end gap-2">
                <Button variant="secondary" onClick={() => setTarget(null)}>
                  Voltar
                </Button>
                <Button
                  type="submit"
                  variant={target === "active" ? "primary" : "danger"}
                  loading={pending}
                >
                  {COPY[target].button}
                </Button>
              </div>
            </form>
          </DialogContent>
        ) : null}
      </Dialog>
    </>
  );
}

/** Nova tentativa de provisionamento após falha (o schema parcial já foi removido). */
export function RetryProvisioningForm({ tenantId }: { tenantId: string }) {
  const { run, pending, error } = useAction();

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    await run(() =>
      bff("POST", `platform/tenants/${tenantId}/retry-provisioning`, {
        admin_name: String(data.get("admin_name") ?? "").trim(),
        admin_email: String(data.get("admin_email") ?? "").trim(),
      }),
    );
  }

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-3">
      <p className="text-sm">
        O provisionamento falhou e o schema parcial foi removido. Confirme o administrador e tente
        de novo.
      </p>
      {error && Object.keys(error.fieldErrors).length === 0 ? (
        <InlineAlert tone="danger" title="Não foi possível reenviar">
          {error.detail}
        </InlineAlert>
      ) : null}
      <div className="grid gap-3 sm:grid-cols-2">
        <Field
          id="retry-name"
          label="Nome do administrador"
          {...optionalError(error?.fieldErrors.admin_name)}
        >
          {(control) => <Input {...control} name="admin_name" />}
        </Field>
        <Field
          id="retry-email"
          label="E-mail do administrador"
          {...optionalError(error?.fieldErrors.admin_email)}
        >
          {(control) => <Input {...control} name="admin_email" type="email" />}
        </Field>
      </div>
      <Button type="submit" loading={pending} className="self-start">
        Tentar provisionar de novo
      </Button>
    </form>
  );
}
