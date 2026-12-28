"use client";

import { Pencil, Search, Send } from "lucide-react";
import { useRef, useState, type FormEvent, type ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import type { components } from "@/lib/api/schema";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { formatDate } from "@/lib/format";
import {
  CHANGE_FIELDS,
  changedFields,
  fieldLabel,
  fieldList,
  fieldValue,
  PROOF_KINDS,
  type ChangeField,
  type MyData,
  type MyDataPerson,
} from "@/lib/my-data";
import { ACCEPTED_FILES, formatCep, MAX_UPLOAD_MB, uploadForm } from "@/lib/people";

const INPUTS: Partial<Record<ChangeField, React.ComponentProps<typeof Input>>> = {
  birth_date: { type: "date" },
  cpf: { inputMode: "numeric", maxLength: 14 },
  rg_number: { maxLength: 20 },
  rg_issuer: { maxLength: 20 },
  rg_state: { maxLength: 2 },
};

/** Situação do pedido: o que está em análise ou como terminou o último. */
function ChangeStatus({ data }: { data: MyData }) {
  const { run, pending, error } = useAction();
  const { pending_change: waiting, last_decision: last } = data;
  if (waiting) {
    return (
      <InlineAlert
        tone="info"
        title="Alteração aguardando a Secretaria"
        action={
          <Button
            variant="secondary"
            loading={pending}
            onClick={() =>
              void run(() => bff("POST", `people/portal/changes/${waiting.id}/cancel`))
            }
          >
            Cancelar pedido
          </Button>
        }
      >
        <ul>
          {waiting.values.map((v) => (
            <li key={v.field} className="break-words">
              {fieldLabel(v.field)}: <strong>{fieldValue(v.field, v.value)}</strong>
            </li>
          ))}
        </ul>
        <p className="mt-1">
          Pedido em {formatDate(waiting.created_at)}
          {waiting.has_proof ? ", com comprovante" : ""}. Até a resposta, a escola usa os dados
          atuais.
        </p>
        {error ? <p className="text-danger mt-1 font-medium">{error.detail}</p> : null}
      </InlineAlert>
    );
  }
  if (last?.status === "rejected") {
    return (
      <InlineAlert tone="warning" title="A escola não aprovou a última alteração">
        <p>
          {fieldList(last.fields_changed)}, em {formatDate(last.decided_at)}.
        </p>
        <p className="break-words">Motivo: {last.rejection_reason}</p>
      </InlineAlert>
    );
  }
  if (last) {
    return (
      <p className="text-text-muted text-sm">
        Última alteração aprovada em {formatDate(last.decided_at)}: {fieldList(last.fields_changed)}
        .
      </p>
    );
  }
  return null;
}

/** Nome, nascimento e documentos: só mudam depois da aprovação da Secretaria. */
export function IdentityCard({ data }: { data: MyData }) {
  const { run, pending, error, setError } = useAction();
  const [editing, setEditing] = useState(false);
  const [empty, setEmpty] = useState(false);
  const proof = useRef<HTMLInputElement>(null);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const body = changedFields(data.identity, form);
    setEmpty(![...body.keys()].length);
    if (![...body.keys()].length) return;
    const file = proof.current?.files?.[0];
    if (file) {
      body.set("file", file);
      body.set("proof_kind", String(form.get("proof_kind")));
    }
    const result = await run(() =>
      uploadForm<MyData>("POST", `people/portal/${data.person_id}/changes`, body),
    );
    if (result.ok) setEditing(false);
  }

  function toggle(open: boolean) {
    setEditing(open);
    setEmpty(false);
    setError(null);
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Identificação</CardTitle>
        <CardDescription>
          Alterações aqui passam pela Secretaria, porque valem para contrato e documentos escolares.
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <ChangeStatus data={data} />
        {editing ? (
          <form onSubmit={submit} noValidate className="flex flex-col gap-4">
            {empty ? (
              <InlineAlert tone="warning" title="Nada foi alterado">
                Mude ao menos um dado antes de enviar.
              </InlineAlert>
            ) : null}
            {error && Object.keys(error.fieldErrors).length === 0 ? (
              <InlineAlert tone="danger" title="Não foi possível enviar">
                {error.detail}
              </InlineAlert>
            ) : null}
            <div className="grid gap-4 sm:grid-cols-2">
              {CHANGE_FIELDS.map((name) => {
                const message = error?.fieldErrors[name];
                return (
                  <Field
                    key={name}
                    id={`my-${name}`}
                    label={fieldLabel(name)}
                    optional={name !== "full_name"}
                    {...(message ? { error: message } : {})}
                  >
                    {(control) => (
                      <Input
                        {...control}
                        maxLength={200}
                        {...INPUTS[name]}
                        name={name}
                        defaultValue={data.identity[name] ?? ""}
                      />
                    )}
                  </Field>
                );
              })}
            </div>
            <fieldset className="border-border grid gap-4 border-t pt-4 sm:grid-cols-2">
              <legend className="sr-only">Comprovante</legend>
              <Field id="my-proof-kind" label="Tipo do comprovante" optional>
                {(control) => (
                  <Select {...control} name="proof_kind">
                    {PROOF_KINDS.map((k) => (
                      <option key={k.value} value={k.value}>
                        {k.label}
                      </option>
                    ))}
                  </Select>
                )}
              </Field>
              <Field
                id="my-proof"
                label="Foto ou PDF do documento"
                optional
                hint={`Ajuda a Secretaria a conferir. Até ${MAX_UPLOAD_MB} MB.`}
                {...(error?.fieldErrors["file"] ? { error: error.fieldErrors["file"] } : {})}
              >
                {(control) => (
                  <input
                    {...control}
                    ref={proof}
                    type="file"
                    accept={ACCEPTED_FILES}
                    className="file:bg-secondary-container file:text-on-secondary-container w-full text-sm file:mr-3 file:rounded-full file:border-0 file:px-4 file:py-2"
                  />
                )}
              </Field>
            </fieldset>
            <div className="flex flex-wrap gap-2">
              <Button type="submit" loading={pending}>
                <Send aria-hidden="true" />
                Enviar para a Secretaria
              </Button>
              <Button
                type="button"
                variant="ghost"
                disabled={pending}
                onClick={() => toggle(false)}
              >
                Voltar
              </Button>
            </div>
          </form>
        ) : (
          <>
            <dl className="grid gap-3 text-sm sm:grid-cols-2">
              {CHANGE_FIELDS.map((name) => (
                <div key={name}>
                  <dt className="text-text-muted">{fieldLabel(name)}</dt>
                  <dd className="break-words">{fieldValue(name, data.identity[name])}</dd>
                </div>
              ))}
            </dl>
            {data.pending_change ? null : (
              <div>
                <Button variant="secondary" onClick={() => toggle(true)}>
                  <Pencil aria-hidden="true" />
                  Pedir alteração
                </Button>
              </div>
            )}
          </>
        )}
      </CardContent>
    </Card>
  );
}

type Address = NonNullable<MyData["address"]>;
const NO_ADDRESS: Address = {
  postal_code: "",
  street: "",
  number: "",
  complement: "",
  district: "",
  city_ibge_code: "",
  city_name: "",
  state: "",
};

/** Endereço principal. O CEP preenche o resto; `others` recebem o mesmo endereço, se marcados. */
export function AddressCard({ data, others }: { data: MyData; others: readonly MyDataPerson[] }) {
  const { run, pending, error } = useAction();
  const [row, setRow] = useState<Address>(
    data.address
      ? { ...data.address, postal_code: formatCep(data.address.postal_code) }
      : NO_ADDRESS,
  );
  const [alsoFor, setAlsoFor] = useState<string[]>([]);
  const [message, setMessage] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const change = (patch: Partial<Address>) => {
    setSaved(false);
    setRow((r) => ({ ...r, ...patch }));
  };

  async function lookup() {
    const cep = row.postal_code.replace(/\D/g, "");
    setMessage(null);
    if (cep.length !== 8) return setMessage("Informe o CEP com 8 números.");
    const result = await bff<components["schemas"]["AddressLookup"]>(
      "GET",
      `people/portal/address-lookup/${cep}`,
    );
    if (!result.ok) return setMessage("CEP não encontrado. Preencha o endereço.");
    const { street, district, city_name, city_ibge_code, state } = result.data;
    change({ street, district, city_name, city_ibge_code, state });
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const result = await run(() =>
      bff("PUT", `people/portal/${data.person_id}/address`, { ...row, also_for: alsoFor }),
    );
    setSaved(result.ok);
  }

  const field = (
    name: keyof Address,
    label: string,
    props: React.ComponentProps<typeof Input> & { optional?: boolean; wide?: boolean } = {},
    extra?: ReactNode,
  ) => {
    const { optional = false, wide = false, ...input } = props;
    // Os erros de regra vêm com a posição na lista de endereços; aqui só há um.
    const problem = error?.fieldErrors[name] ?? error?.fieldErrors[`addresses.0.${name}`];
    return (
      <Field
        id={`my-address-${name}`}
        label={label}
        optional={optional}
        {...(wide ? { className: "sm:col-span-2" } : {})}
        {...(problem ? { error: problem } : {})}
      >
        {(control) => (
          <div className="flex gap-2">
            <Input
              {...control}
              {...input}
              value={row[name]}
              onChange={(e) =>
                // Cidade digitada à mão: o código do IBGE da consulta deixa de valer.
                change({
                  [name]: e.target.value,
                  ...(name === "city_name" || name === "state" ? { city_ibge_code: "" } : {}),
                })
              }
            />
            {extra}
          </div>
        )}
      </Field>
    );
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle>Endereço</CardTitle>
        <CardDescription>A mudança vale assim que você salva.</CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={submit} noValidate className="flex flex-col gap-4">
          {error && Object.keys(error.fieldErrors).length === 0 ? (
            <InlineAlert tone="danger" title="Não foi possível salvar">
              {error.detail}
            </InlineAlert>
          ) : null}
          {message ? <InlineAlert tone="info" title={message} /> : null}
          <div className="grid gap-4 sm:grid-cols-2">
            {field(
              "postal_code",
              "CEP",
              { inputMode: "numeric", maxLength: 9, autoComplete: "postal-code" },
              <Button
                type="button"
                variant="secondary"
                aria-label="Buscar endereço pelo CEP"
                onClick={() => void lookup()}
              >
                <Search aria-hidden="true" />
              </Button>,
            )}
            {field("number", "Número", { maxLength: 20 })}
            {field("street", "Rua ou avenida", { maxLength: 150, wide: true })}
            {field("complement", "Complemento", { maxLength: 80, optional: true })}
            {field("district", "Bairro", { maxLength: 80 })}
            {field("city_name", "Cidade", { maxLength: 80 })}
            {field("state", "UF", { maxLength: 2 })}
          </div>
          {others.length > 0 ? (
            <fieldset className="flex flex-col gap-2 text-sm">
              <legend className="mb-2 font-medium">Usar o mesmo endereço para</legend>
              {others.map((p) => (
                <label key={p.person_id} className="flex min-h-6 items-center gap-2">
                  <input
                    type="checkbox"
                    className="size-4"
                    checked={alsoFor.includes(p.person_id)}
                    onChange={(e) =>
                      setAlsoFor((ids) =>
                        e.target.checked
                          ? [...ids, p.person_id]
                          : ids.filter((id) => id !== p.person_id),
                      )
                    }
                  />
                  {p.is_self ? `${p.name} (você)` : p.name}
                </label>
              ))}
            </fieldset>
          ) : null}
          <div className="flex flex-wrap items-center gap-3">
            <Button type="submit" loading={pending}>
              Salvar endereço
            </Button>
            <p role="status" className="text-success text-sm font-medium">
              {saved ? "Endereço salvo." : ""}
            </p>
          </div>
        </form>
      </CardContent>
    </Card>
  );
}
