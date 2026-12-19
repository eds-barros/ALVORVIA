"use client";

import { UserPlus } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";

export interface RoleOption {
  code: string;
  name: string;
}

/** Convite de usuário com perfil inicial (RF-IAM-009, HU-IAM-005). Tudo ou nada. */
export function InviteUserDialog({ roles }: { roles: readonly RoleOption[] }) {
  const [open, setOpen] = useState(false);
  const { run, pending, error, setError } = useAction();

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const result = await run(() =>
      bff("POST", "access/users", {
        email: String(data.get("email") ?? "").trim(),
        display_name: String(data.get("display_name") ?? "").trim(),
        roles: [{ role: String(data.get("role") ?? "") }],
      }),
    );
    if (result.ok) setOpen(false);
  }

  const fieldError = (name: string) => error?.fieldErrors[name];

  return (
    <Dialog
      open={open}
      onOpenChange={(value) => {
        setOpen(value);
        setError(null);
      }}
    >
      <Button onClick={() => setOpen(true)}>
        <UserPlus aria-hidden="true" />
        Convidar usuário
      </Button>
      <DialogContent>
        <DialogTitle>Convidar usuário</DialogTitle>
        <DialogDescription>
          A pessoa recebe um e-mail para definir a senha. O convite vale por 7 dias.
        </DialogDescription>
        <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
          {error && Object.keys(error.fieldErrors).length === 0 ? (
            <InlineAlert tone="danger" title="Não foi possível convidar">
              {error.detail}
            </InlineAlert>
          ) : null}
          <Field id="invite-name" label="Nome" {...optionalError(fieldError("display_name"))}>
            {(control) => <Input {...control} name="display_name" autoComplete="off" />}
          </Field>
          <Field id="invite-email" label="E-mail" {...optionalError(fieldError("email"))}>
            {(control) => <Input {...control} name="email" type="email" autoComplete="off" />}
          </Field>
          <Field id="invite-role" label="Perfil" {...optionalError(fieldError("roles"))}>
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
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setOpen(false)}>
              Cancelar
            </Button>
            <Button type="submit" loading={pending}>
              Enviar convite
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export function optionalError(message: string | undefined): { error?: string } {
  return message ? { error: message } : {};
}
