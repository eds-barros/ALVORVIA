"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";

import { optionalError } from "./invite-user-dialog";

export interface PermissionOption {
  code: string;
  module: string;
  description: string;
  is_sensitive?: boolean;
}

export interface RoleValues {
  id?: string;
  code: string;
  name: string;
  description: string;
  requires_mfa: boolean;
  permissions: readonly string[];
}

const MODULE_NAMES: Readonly<Record<string, string>> = {
  access: "Usuários e perfis",
  audit: "Auditoria",
  communication: "Comunicação",
};

/** Agrupa o catálogo por módulo, na ordem do código. */
export function groupPermissions(
  permissions: readonly PermissionOption[],
): [string, PermissionOption[]][] {
  const groups = new Map<string, PermissionOption[]>();
  for (const permission of [...permissions].sort((a, b) => a.code.localeCompare(b.code))) {
    const list = groups.get(permission.module) ?? [];
    list.push(permission);
    groups.set(permission.module, list);
  }
  return [...groups.entries()];
}

/**
 * Criação e edição de perfil personalizado (RF-IAM-006). O administrador só concede
 * permissões que ele mesmo tem; a API confere de novo (`cannot_grant_permission`).
 */
export function RoleForm({
  catalog,
  initial,
  readOnly = false,
}: {
  catalog: readonly PermissionOption[];
  initial?: RoleValues;
  readOnly?: boolean;
}) {
  const router = useRouter();
  const { run, pending, error } = useAction();
  const [confirmDelete, setConfirmDelete] = useState(false);
  const editing = Boolean(initial?.id);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const body = {
      code: String(data.get("code") ?? "").trim(),
      name: String(data.get("name") ?? "").trim(),
      description: String(data.get("description") ?? "").trim(),
      requires_mfa: data.get("requires_mfa") === "on",
      permissions: data.getAll("permissions").map(String),
    };
    const result = await run(
      () =>
        initial?.id
          ? bff<{ id: string }>("PUT", `access/roles/${initial.id}`, body)
          : bff<{ id: string }>("POST", "access/roles", body),
      { refresh: editing },
    );
    if (result.ok && !editing) router.push(`/app/perfis/${result.data.id}`);
  }

  async function onDelete() {
    if (!initial?.id) return;
    const result = await run(() => bff("DELETE", `access/roles/${initial.id}`), {
      refresh: false,
    });
    if (result.ok) router.push("/app/perfis");
    else setConfirmDelete(false);
  }

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-6">
      {error && Object.keys(error.fieldErrors).length === 0 ? (
        <InlineAlert tone="danger" title="Não foi possível salvar">
          {error.detail}
        </InlineAlert>
      ) : null}
      <fieldset disabled={readOnly} className="grid gap-4 sm:grid-cols-2">
        <legend className="sr-only">Dados do perfil</legend>
        <Field id="role-name" label="Nome" {...optionalError(error?.fieldErrors.name)}>
          {(control) => <Input {...control} name="name" defaultValue={initial?.name ?? ""} />}
        </Field>
        <Field
          id="role-code"
          label="Código"
          hint="Letras minúsculas, números e hífen. Não muda depois."
          {...optionalError(error?.fieldErrors.code)}
        >
          {(control) => (
            <Input
              {...control}
              name="code"
              defaultValue={initial?.code ?? ""}
              readOnly={editing}
              pattern="[a-z0-9-]+"
            />
          )}
        </Field>
        <Field id="role-description" label="Descrição" optional className="sm:col-span-2">
          {(control) => (
            <Input {...control} name="description" defaultValue={initial?.description ?? ""} />
          )}
        </Field>
        <label className="flex items-center gap-2 text-sm sm:col-span-2">
          <input
            type="checkbox"
            name="requires_mfa"
            defaultChecked={initial?.requires_mfa ?? false}
            className="size-4"
          />
          Exigir verificação em duas etapas de quem tiver este perfil
        </label>
      </fieldset>

      <fieldset disabled={readOnly} className="flex flex-col gap-4">
        <legend className="mb-2 font-semibold">Permissões</legend>
        {error?.fieldErrors.permissions ? (
          <p role="alert" className="text-danger text-sm font-medium">
            {error.fieldErrors.permissions}
          </p>
        ) : null}
        {groupPermissions(catalog).map(([module, items]) => (
          <fieldset key={module} className="border-border bg-surface rounded-md border p-4">
            <legend className="px-1 text-sm font-medium">{MODULE_NAMES[module] ?? module}</legend>
            <ul className="flex flex-col">
              {items.map((permission) => (
                <li key={permission.code} className="even:bg-surface-stripe rounded-sm px-2 py-1.5">
                  <label className="flex items-start gap-2 text-sm">
                    <input
                      type="checkbox"
                      name="permissions"
                      value={permission.code}
                      defaultChecked={initial?.permissions.includes(permission.code) ?? false}
                      className="mt-0.5 size-4"
                    />
                    <span>
                      {permission.description}
                      {permission.is_sensitive ? (
                        <span className="text-warning"> (dado sensível)</span>
                      ) : null}
                      <span className="text-text-muted block font-mono text-xs">
                        {permission.code}
                      </span>
                    </span>
                  </label>
                </li>
              ))}
            </ul>
          </fieldset>
        ))}
      </fieldset>

      {readOnly ? null : (
        <div className="flex flex-wrap justify-between gap-2">
          {editing ? (
            <Button variant="danger" onClick={() => setConfirmDelete(true)}>
              Excluir perfil
            </Button>
          ) : (
            <span />
          )}
          <Button type="submit" loading={pending}>
            {editing ? "Salvar alterações" : "Criar perfil"}
          </Button>
        </div>
      )}
      <ConfirmDialog
        open={confirmDelete}
        onOpenChange={setConfirmDelete}
        title="Excluir este perfil?"
        consequence="Só é possível excluir perfis sem pessoas atribuídas. A exclusão não pode ser desfeita."
        confirmLabel="Excluir perfil"
        destructive
        loading={pending}
        onConfirm={() => void onDelete()}
      />
    </form>
  );
}
