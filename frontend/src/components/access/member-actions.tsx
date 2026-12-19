"use client";

import { Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";

import { optionalError, type RoleOption } from "./invite-user-dialog";

type StatusChange = "active" | "suspended" | "revoked";

const STATUS_COPY: Record<StatusChange, { button: string; title: string; consequence: string }> = {
  suspended: {
    button: "Suspender acesso",
    title: "Suspender o acesso?",
    consequence:
      "As sessões abertas são encerradas na hora. O acesso pode ser reativado depois, com os mesmos perfis.",
  },
  revoked: {
    button: "Revogar acesso",
    title: "Revogar o acesso?",
    consequence:
      "As sessões são encerradas e os perfis desta instituição são removidos. Para voltar, será preciso um novo convite.",
  },
  active: {
    button: "Reativar acesso",
    title: "Reativar o acesso?",
    consequence: "A pessoa volta a entrar com os perfis que já tinha.",
  },
};

/** Suspender, revogar, reativar e reenviar convite (HU-IAM-005). */
export function MemberStatusActions({ userId, status }: { userId: string; status: string }) {
  const [pendingChange, setPendingChange] = useState<StatusChange | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const { run, pending, error } = useAction();

  const options: StatusChange[] =
    status === "active"
      ? ["suspended", "revoked"]
      : status === "suspended"
        ? ["active", "revoked"]
        : status === "invited"
          ? ["revoked"]
          : [];

  async function confirm() {
    if (!pendingChange) return;
    const result = await run(() =>
      bff("POST", `access/users/${userId}/status`, { status: pendingChange }),
    );
    if (result.ok) setPendingChange(null);
  }

  async function resend() {
    const result = await run(() => bff("POST", `access/users/${userId}/resend-invitation`), {
      refresh: false,
    });
    if (result.ok) setNotice("Convite reenviado.");
  }

  return (
    <div className="flex flex-col gap-3">
      {error ? (
        <InlineAlert tone="danger" title="Não foi possível concluir">
          {error.detail}
        </InlineAlert>
      ) : null}
      {notice ? <InlineAlert tone="success" title={notice} /> : null}
      <div className="flex flex-wrap gap-2">
        {status === "invited" ? (
          <Button variant="secondary" loading={pending} onClick={() => void resend()}>
            Reenviar convite
          </Button>
        ) : null}
        {options.map((option) => (
          <Button
            key={option}
            variant={option === "active" ? "primary" : "secondary"}
            onClick={() => setPendingChange(option)}
          >
            {STATUS_COPY[option].button}
          </Button>
        ))}
      </div>
      {pendingChange ? (
        <ConfirmDialog
          open
          onOpenChange={(open) => (open ? null : setPendingChange(null))}
          title={STATUS_COPY[pendingChange].title}
          consequence={STATUS_COPY[pendingChange].consequence}
          confirmLabel={STATUS_COPY[pendingChange].button}
          destructive={pendingChange !== "active"}
          loading={pending}
          onConfirm={() => void confirm()}
        />
      ) : null}
    </div>
  );
}

/** Remove uma atribuição de perfil. */
export function RemoveAssignmentButton({
  userId,
  assignmentId,
  roleName,
}: {
  userId: string;
  assignmentId: string;
  roleName: string;
}) {
  const [open, setOpen] = useState(false);
  const { run, pending, error } = useAction();
  return (
    <>
      <Button
        variant="ghost"
        size="sm"
        aria-label={`Remover o perfil ${roleName}`}
        onClick={() => setOpen(true)}
      >
        <Trash2 aria-hidden="true" />
      </Button>
      <ConfirmDialog
        open={open}
        onOpenChange={setOpen}
        title={`Remover o perfil ${roleName}?`}
        consequence={
          error?.detail ?? "As permissões deste perfil deixam de valer na próxima ação da pessoa."
        }
        confirmLabel="Remover perfil"
        destructive
        loading={pending}
        onConfirm={() =>
          void run(() => bff("DELETE", `access/users/${userId}/roles/${assignmentId}`)).then(
            (result) => (result.ok ? setOpen(false) : null),
          )
        }
      />
    </>
  );
}

/** Atribui um perfil, opcionalmente com data de término (RF-IAM-007). */
export function AssignRoleForm({
  userId,
  roles,
}: {
  userId: string;
  roles: readonly RoleOption[];
}) {
  const { run, pending, error } = useAction();

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const validUntil = String(data.get("valid_until") ?? "");
    const result = await run(() =>
      bff("POST", `access/users/${userId}/roles`, {
        role: String(data.get("role") ?? ""),
        ...(validUntil ? { valid_until: validUntil } : {}),
      }),
    );
    if (result.ok) form.reset();
  }

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-3 sm:flex-row sm:items-end">
      <Field id="assign-role" label="Perfil" className="flex-1">
        {(control) => (
          <Select {...control} name="role" defaultValue={roles[0]?.code}>
            {roles.map((role) => (
              <option key={role.code} value={role.code}>
                {role.name}
              </option>
            ))}
          </Select>
        )}
      </Field>
      <Field
        id="assign-until"
        label="Válido até"
        optional
        {...optionalError(error?.fieldErrors.valid_until)}
      >
        {(control) => <Input {...control} name="valid_until" type="date" />}
      </Field>
      <Button type="submit" loading={pending}>
        Atribuir perfil
      </Button>
      {error && !error.fieldErrors.valid_until ? (
        <p role="alert" className="text-danger text-sm font-medium">
          {error.detail}
        </p>
      ) : null}
    </form>
  );
}
