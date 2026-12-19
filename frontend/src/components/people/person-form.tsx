"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { optionalError } from "@/components/access/invite-user-dialog";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import type { components } from "@/lib/api/schema";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { RACE_OPTIONS, SEX_OPTIONS } from "@/lib/people";

type PersonDetail = components["schemas"]["PersonDetail"];

const TEXT_FIELDS = [
  "full_name",
  "social_name",
  "nationality",
  "birth_city_ibge",
  "birth_state",
  "cpf",
  "rg_number",
  "rg_issuer",
  "rg_state",
  "mother_name",
  "father_name",
  "email",
] as const;

/** Corpo do cadastro de pessoa a partir do formulário. */
export function personBody(data: FormData): Record<string, unknown> {
  const body: Record<string, unknown> = {};
  for (const name of TEXT_FIELDS) body[name] = String(data.get(name) ?? "").trim();
  body.birth_date = String(data.get("birth_date") ?? "") || null;
  body.sex = String(data.get("sex") ?? "not_informed");
  body.race_color = String(data.get("race_color") ?? "not_declared");
  body.cpf = body.cpf ? body.cpf : null;
  if (!body.nationality) body.nationality = "BR";
  return body;
}

export interface PersonFormProps {
  initial?: PersonDetail;
  /** Sem `people.identity.view`, CPF e RG chegam mascarados e não são editados aqui. */
  canEditIdentity: boolean;
}

/** Dados pessoais (RF-CAD-001) com alerta de duplicidade (RN-CAD-001). */
export function PersonForm({ initial, canEditIdentity }: PersonFormProps) {
  const router = useRouter();
  const { run, pending, error } = useAction();
  const [lastBody, setLastBody] = useState<Record<string, unknown> | null>(null);

  async function save(body: Record<string, unknown>) {
    const result = await run<PersonDetail>(
      () => (initial ? bff("PUT", `people/${initial.id}`, body) : bff("POST", "people", body)),
      { refresh: Boolean(initial) },
    );
    if (result.ok) {
      if (!initial) router.push(`/app/pessoas/${result.data.id}`);
    } else if (result.error.code === "person_possible_duplicate") {
      setLastBody(body);
    }
  }

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const body = personBody(new FormData(event.currentTarget));
    if (initial && !canEditIdentity) {
      body.cpf = initial.cpf;
      body.rg_number = initial.rg_number;
    }
    await save(body);
  }

  const err = (name: string) => optionalError(error?.fieldErrors[name]);
  const text = (name: (typeof TEXT_FIELDS)[number]) => String(initial?.[name] ?? "");
  const existing = error?.fieldErrors.existing_person_id;
  const identityLocked = Boolean(initial) && !canEditIdentity;

  return (
    <form onSubmit={onSubmit} noValidate className="flex max-w-3xl flex-col gap-6">
      {error?.code === "person_cpf_exists" && existing ? (
        <InlineAlert tone="warning" title="CPF já cadastrado">
          Esta pessoa já existe no cadastro. Use o cadastro existente para não duplicar.{" "}
          <Link href={`/app/pessoas/${existing}`} className="font-medium underline">
            Abrir cadastro existente
          </Link>
        </InlineAlert>
      ) : null}
      {error?.code === "person_possible_duplicate" && lastBody ? (
        <InlineAlert
          tone="warning"
          title="Possível duplicidade"
          action={
            <Button
              type="button"
              variant="secondary"
              loading={pending}
              onClick={() => void save({ ...lastBody, confirm_duplicate: true })}
            >
              Criar mesmo assim
            </Button>
          }
        >
          Há cadastro com o mesmo nome, data de nascimento e mãe. Confira antes de criar outro.{" "}
          {existing ? (
            <Link href={`/app/pessoas/${existing}`} className="font-medium underline">
              Ver cadastro semelhante
            </Link>
          ) : null}
        </InlineAlert>
      ) : null}
      {error &&
      !["person_cpf_exists", "person_possible_duplicate"].includes(error.code) &&
      Object.keys(error.fieldErrors).length === 0 ? (
        <InlineAlert tone="danger" title="Não foi possível salvar">
          {error.detail}
        </InlineAlert>
      ) : null}

      <fieldset className="border-border bg-surface grid gap-4 rounded-md border p-4 sm:grid-cols-2">
        <legend className="px-1 text-sm font-semibold">Identificação</legend>
        <Field id="person-name" label="Nome civil" {...err("full_name")}>
          {(c) => (
            <Input {...c} name="full_name" defaultValue={text("full_name")} maxLength={200} />
          )}
        </Field>
        <Field
          id="person-social"
          label="Nome social"
          optional
          hint="Quando informado, é o nome exibido"
          {...err("social_name")}
        >
          {(c) => (
            <Input {...c} name="social_name" defaultValue={text("social_name")} maxLength={200} />
          )}
        </Field>
        <Field id="person-birth" label="Data de nascimento" optional {...err("birth_date")}>
          {(c) => (
            <Input {...c} type="date" name="birth_date" defaultValue={initial?.birth_date ?? ""} />
          )}
        </Field>
        <Field id="person-sex" label="Sexo" {...err("sex")}>
          {(c) => (
            <Select {...c} name="sex" defaultValue={initial?.sex ?? "not_informed"}>
              {SEX_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field
          id="person-race"
          label="Cor/raça"
          hint="Categorias do IBGE; a pessoa pode não declarar"
          {...err("race_color")}
        >
          {(c) => (
            <Select {...c} name="race_color" defaultValue={initial?.race_color ?? "not_declared"}>
              {RACE_OPTIONS.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </Select>
          )}
        </Field>
        <Field id="person-email" label="E-mail" optional {...err("email")}>
          {(c) => <Input {...c} type="email" name="email" defaultValue={text("email")} />}
        </Field>
      </fieldset>

      <fieldset className="border-border bg-surface grid gap-4 rounded-md border p-4 sm:grid-cols-3">
        <legend className="px-1 text-sm font-semibold">Documentos</legend>
        <Field
          id="person-cpf"
          label="CPF"
          optional
          {...(identityLocked ? { hint: "Visível só para quem consulta documentos" } : {})}
          {...err("cpf")}
        >
          {(c) => (
            <Input
              {...c}
              name="cpf"
              defaultValue={text("cpf")}
              inputMode="numeric"
              maxLength={14}
              disabled={identityLocked}
            />
          )}
        </Field>
        <Field id="person-rg" label="RG" optional {...err("rg_number")}>
          {(c) => (
            <Input
              {...c}
              name="rg_number"
              defaultValue={text("rg_number")}
              maxLength={20}
              disabled={identityLocked}
            />
          )}
        </Field>
        <div className="grid grid-cols-2 gap-4">
          <Field id="person-rg-issuer" label="Órgão" optional {...err("rg_issuer")}>
            {(c) => (
              <Input {...c} name="rg_issuer" defaultValue={text("rg_issuer")} maxLength={20} />
            )}
          </Field>
          <Field id="person-rg-state" label="UF" optional {...err("rg_state")}>
            {(c) => <Input {...c} name="rg_state" defaultValue={text("rg_state")} maxLength={2} />}
          </Field>
        </div>
      </fieldset>

      <fieldset className="border-border bg-surface grid gap-4 rounded-md border p-4 sm:grid-cols-2">
        <legend className="px-1 text-sm font-semibold">Filiação e naturalidade</legend>
        <Field id="person-mother" label="Nome da mãe" optional {...err("mother_name")}>
          {(c) => <Input {...c} name="mother_name" defaultValue={text("mother_name")} />}
        </Field>
        <Field id="person-father" label="Nome do pai" optional {...err("father_name")}>
          {(c) => <Input {...c} name="father_name" defaultValue={text("father_name")} />}
        </Field>
        <Field
          id="person-nationality"
          label="Nacionalidade"
          hint="Código ISO, ex.: BR"
          {...err("nationality")}
        >
          {(c) => (
            <Input
              {...c}
              name="nationality"
              defaultValue={text("nationality") || "BR"}
              maxLength={2}
            />
          )}
        </Field>
        <div className="grid grid-cols-2 gap-4">
          <Field id="person-birth-state" label="UF de nascimento" optional {...err("birth_state")}>
            {(c) => (
              <Input {...c} name="birth_state" defaultValue={text("birth_state")} maxLength={2} />
            )}
          </Field>
          <Field
            id="person-birth-city"
            label="Município (IBGE)"
            optional
            {...err("birth_city_ibge")}
          >
            {(c) => (
              <Input
                {...c}
                name="birth_city_ibge"
                defaultValue={text("birth_city_ibge")}
                inputMode="numeric"
                maxLength={7}
              />
            )}
          </Field>
        </div>
      </fieldset>

      <div className="flex gap-2">
        <Button type="submit" loading={pending}>
          {initial ? "Salvar dados pessoais" : "Cadastrar pessoa"}
        </Button>
        {!initial ? (
          <Button asChild variant="ghost">
            <Link href="/app/pessoas">Cancelar</Link>
          </Button>
        ) : null}
      </div>
    </form>
  );
}
