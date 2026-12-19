"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import type { FormEvent } from "react";

import { optionalError } from "@/components/access/invite-user-dialog";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import type { components } from "@/lib/api/schema";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { UNIT_KINDS } from "@/lib/institution";

type Unit = components["schemas"]["Unit"];

const TEXT_FIELDS = [
  "code",
  "name",
  "cnpj",
  "inep_code",
  "emec_code",
  "timezone",
  "postal_code",
  "street",
  "number",
  "complement",
  "district",
  "city_ibge_code",
  "city_name",
  "state",
  "phone",
  "email",
] as const;

/** Monta o corpo do cadastro de unidade a partir do formulário. */
export function unitBody(data: FormData): Record<string, unknown> {
  const body: Record<string, unknown> = {};
  for (const name of TEXT_FIELDS) body[name] = String(data.get(name) ?? "").trim();
  body.kind = String(data.get("kind") ?? "school");
  body.offers_basic = data.get("offers_basic") === "on";
  body.offers_higher = data.get("offers_higher") === "on";
  body.is_active = data.get("is_active") === "on";
  const parent = String(data.get("parent_id") ?? "");
  body.parent_id = parent || null;
  if (!body.timezone) body.timezone = "America/Sao_Paulo";
  return body;
}

export interface UnitFormProps {
  initial?: Unit;
  /** Unidades que podem ser vinculadoras (polo → campus). */
  parents: ReadonlyArray<{ id: string; name: string }>;
}

/** Cadastro e edição de unidade (HU-NUC-001). */
export function UnitForm({ initial, parents }: UnitFormProps) {
  const router = useRouter();
  const { run, pending, error } = useAction();

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const body = unitBody(new FormData(event.currentTarget));
    const result = await run<Unit>(
      () =>
        initial
          ? bff("PUT", `institution/units/${initial.id}`, body)
          : bff("POST", "institution/units", body),
      { refresh: false },
    );
    if (result.ok) {
      router.push("/app/unidades");
      router.refresh();
    }
  }

  const err = (name: string) => optionalError(error?.fieldErrors[name]);
  const text = (name: (typeof TEXT_FIELDS)[number]) => (initial ? String(initial[name] ?? "") : "");
  const options = parents.filter((p) => p.id !== initial?.id);

  return (
    <form onSubmit={onSubmit} noValidate className="flex max-w-3xl flex-col gap-6">
      {error && Object.keys(error.fieldErrors).length === 0 ? (
        <InlineAlert tone="danger" title="Não foi possível salvar">
          {error.detail}
        </InlineAlert>
      ) : null}

      <fieldset className="border-border bg-surface grid gap-4 rounded-md border p-4 sm:grid-cols-2">
        <legend className="px-1 text-sm font-semibold">Identificação</legend>
        <Field id="unit-code" label="Código" hint="Até 20 letras ou números" {...err("code")}>
          {(control) => (
            <Input {...control} name="code" defaultValue={text("code")} maxLength={20} />
          )}
        </Field>
        <Field id="unit-name" label="Nome" {...err("name")}>
          {(control) => (
            <Input {...control} name="name" defaultValue={text("name")} maxLength={150} />
          )}
        </Field>
        <Field id="unit-kind" label="Tipo" {...err("kind")}>
          {(control) => (
            <Select {...control} name="kind" defaultValue={initial?.kind ?? "school"}>
              {UNIT_KINDS.map((k) => (
                <option key={k.value} value={k.value}>
                  {k.label}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field id="unit-parent" label="Vinculada a" optional {...err("parent_id")}>
          {(control) => (
            <Select {...control} name="parent_id" defaultValue={initial?.parent_id ?? ""}>
              <option value="">Nenhuma</option>
              {options.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <div className="flex flex-col gap-2 sm:col-span-2">
          <span className="text-sm font-medium">Níveis de ensino ofertados</span>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              name="offers_basic"
              defaultChecked={initial?.offers_basic ?? true}
              className="size-4"
            />
            Educação básica (séries, turmas e bimestres)
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              name="offers_higher"
              defaultChecked={initial?.offers_higher ?? false}
              className="size-4"
            />
            Educação superior (cursos, matrizes e semestres)
          </label>
          {error?.fieldErrors.offers_basic || error?.fieldErrors.offers_higher ? (
            <p className="text-danger text-sm" role="alert">
              {error.fieldErrors.offers_basic ?? error.fieldErrors.offers_higher}
            </p>
          ) : null}
        </div>
        <label className="flex items-center gap-2 text-sm sm:col-span-2">
          <input
            type="checkbox"
            name="is_active"
            defaultChecked={initial?.is_active ?? true}
            className="size-4"
          />
          Unidade em operação
        </label>
      </fieldset>

      <fieldset className="border-border bg-surface grid gap-4 rounded-md border p-4 sm:grid-cols-3">
        <legend className="px-1 text-sm font-semibold">Registros oficiais</legend>
        <Field id="unit-cnpj" label="CNPJ" optional {...err("cnpj")}>
          {(control) => (
            <Input {...control} name="cnpj" defaultValue={text("cnpj")} inputMode="numeric" />
          )}
        </Field>
        <Field id="unit-inep" label="Código INEP" optional {...err("inep_code")}>
          {(control) => (
            <Input
              {...control}
              name="inep_code"
              defaultValue={text("inep_code")}
              inputMode="numeric"
            />
          )}
        </Field>
        <Field id="unit-emec" label="Código e-MEC" optional {...err("emec_code")}>
          {(control) => <Input {...control} name="emec_code" defaultValue={text("emec_code")} />}
        </Field>
      </fieldset>

      <fieldset className="border-border bg-surface grid gap-4 rounded-md border p-4 sm:grid-cols-3">
        <legend className="px-1 text-sm font-semibold">Endereço e contato</legend>
        <Field id="unit-cep" label="CEP" optional {...err("postal_code")}>
          {(control) => (
            <Input
              {...control}
              name="postal_code"
              defaultValue={text("postal_code")}
              inputMode="numeric"
            />
          )}
        </Field>
        <div className="sm:col-span-2">
          <Field id="unit-street" label="Logradouro" optional {...err("street")}>
            {(control) => <Input {...control} name="street" defaultValue={text("street")} />}
          </Field>
        </div>
        <Field id="unit-number" label="Número" optional {...err("number")}>
          {(control) => <Input {...control} name="number" defaultValue={text("number")} />}
        </Field>
        <Field id="unit-complement" label="Complemento" optional {...err("complement")}>
          {(control) => <Input {...control} name="complement" defaultValue={text("complement")} />}
        </Field>
        <Field id="unit-district" label="Bairro" optional {...err("district")}>
          {(control) => <Input {...control} name="district" defaultValue={text("district")} />}
        </Field>
        <Field id="unit-city" label="Município" optional {...err("city_name")}>
          {(control) => <Input {...control} name="city_name" defaultValue={text("city_name")} />}
        </Field>
        <Field id="unit-ibge" label="Código IBGE do município" optional {...err("city_ibge_code")}>
          {(control) => (
            <Input
              {...control}
              name="city_ibge_code"
              defaultValue={text("city_ibge_code")}
              inputMode="numeric"
            />
          )}
        </Field>
        <Field id="unit-state" label="UF" optional {...err("state")}>
          {(control) => (
            <Input {...control} name="state" defaultValue={text("state")} maxLength={2} />
          )}
        </Field>
        <Field id="unit-phone" label="Telefone" optional {...err("phone")}>
          {(control) => <Input {...control} name="phone" type="tel" defaultValue={text("phone")} />}
        </Field>
        <Field id="unit-email" label="E-mail institucional" optional {...err("email")}>
          {(control) => (
            <Input {...control} name="email" type="email" defaultValue={text("email")} />
          )}
        </Field>
        <Field id="unit-tz" label="Fuso horário" {...err("timezone")}>
          {(control) => (
            <Input
              {...control}
              name="timezone"
              defaultValue={initial?.timezone ?? "America/Sao_Paulo"}
            />
          )}
        </Field>
      </fieldset>

      <div className="flex justify-end gap-2">
        <Button asChild variant="secondary">
          <Link href="/app/unidades">Cancelar</Link>
        </Button>
        <Button type="submit" loading={pending}>
          {initial ? "Salvar alterações" : "Cadastrar unidade"}
        </Button>
      </div>
    </form>
  );
}
