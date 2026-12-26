"use client";

import { Plus, Search, Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { CardTitle } from "@/components/ui/card";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import type { components } from "@/lib/api/schema";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { ADDRESS_KINDS, CONTACT_KINDS, formatCep, formatPhone, labelOf } from "@/lib/people";
import { cn } from "@/lib/utils";

type PersonDetail = components["schemas"]["PersonDetail"];
type AddressLookup = components["schemas"]["AddressLookup"];

interface ContactRow {
  kind: string;
  value: string;
  is_primary: boolean;
}

interface AddressRow {
  kind: string;
  postal_code: string;
  street: string;
  number: string;
  complement: string;
  district: string;
  city_ibge_code: string;
  city_name: string;
  state: string;
  zone: string;
  is_primary: boolean;
}

interface EmergencyRow {
  name: string;
  relationship: string;
  phone: string;
}

const EMPTY_ADDRESS: AddressRow = {
  kind: "residential",
  postal_code: "",
  street: "",
  number: "",
  complement: "",
  district: "",
  city_ibge_code: "",
  city_name: "",
  state: "",
  zone: "",
  is_primary: false,
};

function Section({
  title,
  description,
  asCard = false,
  children,
}: {
  title: string;
  description?: string;
  /** Cartão de página, como os vizinhos no portal; na ficha, é uma seção dentro da aba. */
  asCard?: boolean;
  children: React.ReactNode;
}) {
  return (
    <section
      className={cn(
        "border-border bg-surface flex flex-col gap-3 border",
        asCard ? "rounded-lg p-5" : "rounded-md p-4",
      )}
    >
      <div className={cn(asCard && "flex flex-col gap-1")}>
        {asCard ? (
          <CardTitle>{title}</CardTitle>
        ) : (
          <h3 className="text-sm font-semibold">{title}</h3>
        )}
        {description ? <p className="text-text-muted text-sm">{description}</p> : null}
      </div>
      {children}
    </section>
  );
}

function ErrorAlert({ detail, fields }: { detail: string; fields: Record<string, string> }) {
  // A API aponta a linha pelo índice (`contacts.0.value`); quem lê a tela conta a partir de 1.
  const messages = Object.entries(fields).map(([k, v]) => {
    const row = /\.(\d+)\./.exec(k)?.[1];
    return row === undefined ? v : `Item ${Number(row) + 1}: ${v}`;
  });
  return (
    <InlineAlert tone="danger" title="Não foi possível salvar">
      {messages.length ? messages.join(" · ") : detail}
    </InlineAlert>
  );
}

/** Telefones e e-mails (um principal por tipo). `path`: no portal, a rota de Meus dados. */
export function ContactsEditor({
  person,
  canEdit,
  path = `people/${person.id}/contacts`,
  asCard,
}: {
  person: Pick<PersonDetail, "id" | "contacts">;
  canEdit: boolean;
  path?: string;
  asCard?: boolean;
}) {
  const { run, pending, error } = useAction();
  const [rows, setRows] = useState<ContactRow[]>(
    person.contacts.map((c) => ({ kind: c.kind, value: c.value, is_primary: c.is_primary })),
  );
  const update = (i: number, patch: Partial<ContactRow>) =>
    setRows((r) => r.map((row, j) => (j === i ? { ...row, ...patch } : row)));

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    await run(() => bff("PUT", path, { contacts: rows }));
  }

  if (!canEdit) {
    return (
      <Section title="Contatos">
        {person.contacts.length === 0 ? (
          <p className="text-text-muted text-sm">Nenhum contato cadastrado.</p>
        ) : (
          <ul className="text-sm">
            {person.contacts.map((c) => (
              <li key={c.id}>
                {labelOf(CONTACT_KINDS, c.kind)}:{" "}
                {c.kind === "email" ? c.value : formatPhone(c.value)}
                {c.is_primary ? " (principal)" : ""}
              </li>
            ))}
          </ul>
        )}
      </Section>
    );
  }

  return (
    <Section
      title="Contatos"
      description="Telefones com DDD. Marque um principal por tipo."
      asCard={asCard}
    >
      <form onSubmit={onSubmit} className="flex flex-col gap-3" noValidate>
        {error ? <ErrorAlert detail={error.detail} fields={error.fieldErrors} /> : null}
        {rows.map((row, i) => (
          <div key={i} className="grid items-center gap-2 sm:grid-cols-[10rem_1fr_auto_auto]">
            <Select
              aria-label={`Tipo do contato ${i + 1}`}
              value={row.kind}
              onChange={(e) => update(i, { kind: e.target.value })}
            >
              {CONTACT_KINDS.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </Select>
            <Input
              aria-label={`Contato ${i + 1}`}
              value={row.value}
              onChange={(e) => update(i, { value: e.target.value })}
            />
            <label className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                className="size-4"
                checked={row.is_primary}
                onChange={(e) => update(i, { is_primary: e.target.checked })}
              />
              Principal
            </label>
            <Button
              type="button"
              variant="ghost"
              aria-label={`Remover contato ${i + 1}`}
              onClick={() => setRows((r) => r.filter((_, j) => j !== i))}
            >
              <Trash2 aria-hidden="true" />
            </Button>
          </div>
        ))}
        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            variant="secondary"
            onClick={() => setRows((r) => [...r, { kind: "mobile", value: "", is_primary: false }])}
          >
            <Plus aria-hidden="true" />
            Adicionar contato
          </Button>
          <Button type="submit" loading={pending}>
            Salvar contatos
          </Button>
        </div>
      </form>
    </Section>
  );
}

/** Endereços; o CEP preenche logradouro, bairro, município e UF (porta AddressLookup). */
export function AddressesEditor({ person, canEdit }: { person: PersonDetail; canEdit: boolean }) {
  const { run, pending, error } = useAction();
  const [rows, setRows] = useState<AddressRow[]>(
    person.addresses.map((a) => ({
      kind: a.kind,
      postal_code: a.postal_code,
      street: a.street,
      number: a.number,
      complement: a.complement,
      district: a.district,
      city_ibge_code: a.city_ibge_code,
      city_name: a.city_name,
      state: a.state,
      zone: a.zone,
      is_primary: a.is_primary,
    })),
  );
  const [lookupMessage, setLookupMessage] = useState<string | null>(null);
  const update = (i: number, patch: Partial<AddressRow>) =>
    setRows((r) => r.map((row, j) => (j === i ? { ...row, ...patch } : row)));

  async function lookup(i: number) {
    const cep = (rows[i]?.postal_code ?? "").replace(/\D/g, "");
    setLookupMessage(null);
    if (cep.length !== 8) {
      setLookupMessage("Informe o CEP com 8 dígitos.");
      return;
    }
    const result = await bff<AddressLookup>("GET", `people/address-lookup/${cep}`);
    if (result.ok) {
      const { street, district, city_name, city_ibge_code, state } = result.data;
      update(i, { postal_code: cep, street, district, city_name, city_ibge_code, state });
    } else {
      setLookupMessage("CEP não encontrado. Preencha o endereço manualmente.");
    }
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    await run(() => bff("PUT", `people/${person.id}/addresses`, { addresses: rows }));
  }

  if (!canEdit) {
    return (
      <Section title="Endereços">
        {person.addresses.length === 0 ? (
          <p className="text-text-muted text-sm">Nenhum endereço cadastrado.</p>
        ) : (
          <ul className="text-sm">
            {person.addresses.map((a) => (
              <li key={a.id}>
                {labelOf(ADDRESS_KINDS, a.kind)}: {a.street}, {a.number}
                {a.complement ? ` ${a.complement}` : ""} — {a.district}, {a.city_name}/{a.state},{" "}
                {formatCep(a.postal_code)}
              </li>
            ))}
          </ul>
        )}
      </Section>
    );
  }

  const field = (i: number, name: keyof AddressRow, label: string, className = "") => (
    <label className={`flex flex-col gap-1 text-sm ${className}`}>
      <span className="font-medium">{label}</span>
      <Input
        value={String(rows[i]?.[name] ?? "")}
        onChange={(e) => update(i, { [name]: e.target.value } as Partial<AddressRow>)}
      />
    </label>
  );

  return (
    <Section title="Endereços" description="Se a consulta do CEP falhar, preencha manualmente.">
      <form onSubmit={onSubmit} className="flex flex-col gap-4" noValidate>
        {error ? <ErrorAlert detail={error.detail} fields={error.fieldErrors} /> : null}
        {lookupMessage ? (
          <InlineAlert tone="info" title="Consulta de CEP">
            {lookupMessage}
          </InlineAlert>
        ) : null}
        {rows.map((row, i) => (
          <fieldset
            key={i}
            className="border-border grid gap-3 rounded-md border p-3 sm:grid-cols-4"
          >
            <legend className="px-1 text-sm font-medium">Endereço {i + 1}</legend>
            <label className="flex flex-col gap-1 text-sm">
              <span className="font-medium">CEP</span>
              <div className="flex gap-1">
                <Input
                  value={row.postal_code}
                  inputMode="numeric"
                  maxLength={9}
                  onChange={(e) => update(i, { postal_code: e.target.value })}
                />
                <Button
                  type="button"
                  variant="secondary"
                  aria-label="Buscar endereço pelo CEP"
                  onClick={() => void lookup(i)}
                >
                  <Search aria-hidden="true" />
                </Button>
              </div>
            </label>
            {field(i, "street", "Logradouro", "sm:col-span-2")}
            {field(i, "number", "Número")}
            {field(i, "complement", "Complemento")}
            {field(i, "district", "Bairro")}
            {field(i, "city_name", "Município")}
            {field(i, "state", "UF")}
            <label className="flex flex-col gap-1 text-sm">
              <span className="font-medium">Tipo</span>
              <Select value={row.kind} onChange={(e) => update(i, { kind: e.target.value })}>
                {ADDRESS_KINDS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </Select>
            </label>
            <label className="flex flex-col gap-1 text-sm">
              <span className="font-medium">Zona</span>
              <Select value={row.zone} onChange={(e) => update(i, { zone: e.target.value })}>
                <option value="">Não informada</option>
                <option value="urban">Urbana</option>
                <option value="rural">Rural</option>
              </Select>
            </label>
            <label className="flex items-center gap-2 self-end text-sm">
              <input
                type="checkbox"
                className="size-4"
                checked={row.is_primary}
                onChange={(e) => update(i, { is_primary: e.target.checked })}
              />
              Principal
            </label>
            <Button
              type="button"
              variant="ghost"
              className="self-end"
              onClick={() => setRows((r) => r.filter((_, j) => j !== i))}
            >
              <Trash2 aria-hidden="true" />
              Remover
            </Button>
          </fieldset>
        ))}
        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            variant="secondary"
            onClick={() => setRows((r) => [...r, { ...EMPTY_ADDRESS, is_primary: r.length === 0 }])}
          >
            <Plus aria-hidden="true" />
            Adicionar endereço
          </Button>
          <Button type="submit" loading={pending}>
            Salvar endereços
          </Button>
        </div>
      </form>
    </Section>
  );
}

/** Contatos de emergência; a ordem define a prioridade de acionamento (RF-CAD-006). */
export function EmergencyContactsEditor({
  person,
  canEdit,
  path = `people/${person.id}/emergency-contacts`,
  asCard,
}: {
  person: Pick<PersonDetail, "id" | "emergency_contacts">;
  canEdit: boolean;
  path?: string;
  asCard?: boolean;
}) {
  const { run, pending, error } = useAction();
  const [rows, setRows] = useState<EmergencyRow[]>(
    person.emergency_contacts.map((c) => ({
      name: c.name,
      relationship: c.relationship,
      phone: c.phone,
    })),
  );
  const update = (i: number, patch: Partial<EmergencyRow>) =>
    setRows((r) => r.map((row, j) => (j === i ? { ...row, ...patch } : row)));

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    await run(() => bff("PUT", path, { contacts: rows }));
  }

  if (!canEdit) {
    return (
      <Section title="Contatos de emergência">
        {person.emergency_contacts.length === 0 ? (
          <p className="text-text-muted text-sm">Nenhum contato de emergência.</p>
        ) : (
          <ol className="list-decimal pl-5 text-sm">
            {person.emergency_contacts.map((c) => (
              <li key={c.id}>
                {c.name} ({c.relationship}) — {formatPhone(c.phone)}
              </li>
            ))}
          </ol>
        )}
      </Section>
    );
  }

  return (
    <Section
      title="Contatos de emergência"
      description="Na ordem em que devem ser acionados."
      asCard={asCard}
    >
      <form onSubmit={onSubmit} className="flex flex-col gap-3" noValidate>
        {error ? <ErrorAlert detail={error.detail} fields={error.fieldErrors} /> : null}
        {rows.map((row, i) => (
          <div key={i} className="grid items-center gap-2 sm:grid-cols-[1fr_10rem_12rem_auto]">
            <Input
              aria-label={`Nome do contato de emergência ${i + 1}`}
              placeholder="Nome"
              value={row.name}
              onChange={(e) => update(i, { name: e.target.value })}
            />
            <Input
              aria-label={`Relação do contato de emergência ${i + 1}`}
              placeholder="Relação"
              value={row.relationship}
              onChange={(e) => update(i, { relationship: e.target.value })}
            />
            <Input
              aria-label={`Telefone do contato de emergência ${i + 1}`}
              placeholder="Telefone"
              inputMode="tel"
              value={row.phone}
              onChange={(e) => update(i, { phone: e.target.value })}
            />
            <Button
              type="button"
              variant="ghost"
              aria-label={`Remover contato de emergência ${i + 1}`}
              onClick={() => setRows((r) => r.filter((_, j) => j !== i))}
            >
              <Trash2 aria-hidden="true" />
            </Button>
          </div>
        ))}
        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            variant="secondary"
            onClick={() => setRows((r) => [...r, { name: "", relationship: "", phone: "" }])}
          >
            <Plus aria-hidden="true" />
            Adicionar contato
          </Button>
          <Button type="submit" loading={pending}>
            Salvar contatos de emergência
          </Button>
        </div>
      </form>
    </Section>
  );
}
