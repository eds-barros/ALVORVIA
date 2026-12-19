"use client";

import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { localDateTimeToIso } from "@/lib/format";

import { optionalError } from "./invite-user-dialog";

/** Autorização temporária do suporte (HU-PLT-005, RF-PLT-008). */
export function GrantSupportForm({ maxHours }: { maxHours: number }) {
  const { run, pending, error, setError } = useAction();

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const expiresAt = localDateTimeToIso(String(data.get("expires_at") ?? ""));
    if (!expiresAt) {
      setError({
        status: 422,
        code: "validation_error",
        detail: "Informe até quando o acesso vale.",
        fieldErrors: { expires_at: "Informe data e hora." },
        retryAfterSeconds: null,
      });
      return;
    }
    const result = await run(() =>
      bff("POST", "access/support-grants", {
        support_email: String(data.get("support_email") ?? "").trim(),
        ticket_reference: String(data.get("ticket_reference") ?? "").trim(),
        expires_at: expiresAt,
      }),
    );
    if (result.ok) form.reset();
  }

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
      {error && Object.keys(error.fieldErrors).length === 0 ? (
        <InlineAlert tone="danger" title="Não foi possível autorizar">
          {error.detail}
        </InlineAlert>
      ) : null}
      <div className="grid gap-4 sm:grid-cols-3">
        <Field
          id="support-email"
          label="E-mail do atendente"
          {...optionalError(error?.fieldErrors.support_email)}
        >
          {(control) => <Input {...control} name="support_email" type="email" />}
        </Field>
        <Field
          id="support-ticket"
          label="Número do chamado"
          {...optionalError(error?.fieldErrors.ticket_reference)}
        >
          {(control) => <Input {...control} name="ticket_reference" maxLength={60} />}
        </Field>
        <Field
          id="support-expires"
          label="Acesso até"
          hint={`Horário de Brasília. Máximo de ${maxHours} horas.`}
          {...optionalError(error?.fieldErrors.expires_at)}
        >
          {(control) => <Input {...control} name="expires_at" type="datetime-local" />}
        </Field>
      </div>
      <Button type="submit" loading={pending} className="self-start">
        Autorizar acesso
      </Button>
    </form>
  );
}

export function RevokeSupportButton({ grantId, name }: { grantId: string; name: string }) {
  const [open, setOpen] = useState(false);
  const { run, pending, error } = useAction();
  return (
    <>
      <Button variant="secondary" size="sm" onClick={() => setOpen(true)}>
        Revogar
      </Button>
      <ConfirmDialog
        open={open}
        onOpenChange={setOpen}
        title={`Revogar o acesso de ${name || "suporte"}?`}
        consequence={
          error?.detail ?? "O atendente perde o acesso na próxima ação e a sessão é encerrada."
        }
        confirmLabel="Revogar acesso"
        destructive
        loading={pending}
        onConfirm={() =>
          void run(() => bff("POST", `access/support-grants/${grantId}/revoke`)).then((r) =>
            r.ok ? setOpen(false) : null,
          )
        }
      />
    </>
  );
}
