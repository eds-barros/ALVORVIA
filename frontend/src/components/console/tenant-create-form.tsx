"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { optionalError } from "@/components/access/invite-user-dialog";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";

export interface PlanOption {
  code: string;
  name: string;
  max_active_students: number;
}

const FIELDS = [
  "display_name",
  "legal_name",
  "cnpj",
  "slug",
  "plan",
  "contact_email",
  "admin_name",
  "admin_email",
] as const;

/**
 * T-051: provisionar instituição. O cadastro é síncrono e o schema é criado em segundo
 * plano; a página de detalhe acompanha a situação "Em provisionamento" (HU-PLT-001).
 */
export function TenantCreateForm({
  plans,
  baseDomain,
}: {
  plans: readonly PlanOption[];
  baseDomain: string;
}) {
  const router = useRouter();
  const { run, pending, error } = useAction();
  const [slug, setSlug] = useState("");

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const body = Object.fromEntries(
      FIELDS.map((name) => [name, String(data.get(name) ?? "").trim()]),
    );
    const result = await run(() => bff<{ id: string }>("POST", "platform/tenants", body), {
      refresh: false,
    });
    if (result.ok) router.push(`/console/instituicoes/${result.data.id}`);
  }

  const fieldError = (name: string) => optionalError(error?.fieldErrors[name]);

  return (
    <form onSubmit={onSubmit} noValidate className="flex max-w-2xl flex-col gap-6">
      {error && Object.keys(error.fieldErrors).length === 0 ? (
        <InlineAlert tone="danger" title="Não foi possível provisionar">
          {error.detail}
        </InlineAlert>
      ) : null}
      <fieldset className="grid gap-4 sm:grid-cols-2">
        <legend className="mb-2 font-semibold">1. Mantenedora</legend>
        <Field id="display_name" label="Nome de exibição" {...fieldError("display_name")}>
          {(control) => <Input {...control} name="display_name" />}
        </Field>
        <Field id="legal_name" label="Razão social" {...fieldError("legal_name")}>
          {(control) => <Input {...control} name="legal_name" />}
        </Field>
        <Field id="cnpj" label="CNPJ" hint="Numérico ou alfanumérico." {...fieldError("cnpj")}>
          {(control) => <Input {...control} name="cnpj" autoComplete="off" />}
        </Field>
        <Field id="contact_email" label="E-mail de contato" {...fieldError("contact_email")}>
          {(control) => <Input {...control} name="contact_email" type="email" />}
        </Field>
      </fieldset>
      <fieldset className="grid gap-4 sm:grid-cols-2">
        <legend className="mb-2 font-semibold">2. Plano e endereço</legend>
        <Field id="plan" label="Plano" {...fieldError("plan")}>
          {(control) => (
            <Select {...control} name="plan" defaultValue={plans[0]?.code}>
              {plans.map((plan) => (
                <option key={plan.code} value={plan.code}>
                  {plan.name} — até {plan.max_active_students.toLocaleString("pt-BR")} alunos ativos
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field
          id="slug"
          label="Subdomínio"
          hint={`${slug || "exemplo"}.${baseDomain} — letras minúsculas e números, começando por letra.`}
          {...fieldError("slug")}
        >
          {(control) => (
            <Input
              {...control}
              name="slug"
              autoComplete="off"
              value={slug}
              onChange={(event) =>
                setSlug(event.target.value.toLowerCase().replace(/[^a-z0-9]/g, ""))
              }
              maxLength={40}
            />
          )}
        </Field>
      </fieldset>
      <fieldset className="grid gap-4 sm:grid-cols-2">
        <legend className="mb-2 font-semibold">3. Administrador da instituição</legend>
        <Field id="admin_name" label="Nome" {...fieldError("admin_name")}>
          {(control) => <Input {...control} name="admin_name" />}
        </Field>
        <Field
          id="admin_email"
          label="E-mail"
          hint="Recebe o convite quando o ambiente estiver pronto."
          {...fieldError("admin_email")}
        >
          {(control) => <Input {...control} name="admin_email" type="email" />}
        </Field>
      </fieldset>
      <Button type="submit" loading={pending} className="self-start">
        Provisionar instituição
      </Button>
    </form>
  );
}
