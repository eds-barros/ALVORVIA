"use client";

import { Pencil, Plus } from "lucide-react";
import { useState, type FormEvent, type ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { formatDocument, type ExpenseCategory, type Supplier } from "@/lib/payables";

interface FieldDef {
  name: string;
  label: string;
  maxLength: number;
  type?: string;
  isOptional?: boolean;
}

const SUPPLIER_FIELDS: FieldDef[] = [
  { name: "name", label: "Nome ou razão social", maxLength: 150 },
  { name: "document", label: "CNPJ ou CPF", maxLength: 20, isOptional: true },
  { name: "email", label: "E-mail", maxLength: 254, type: "email", isOptional: true },
  { name: "phone", label: "Telefone", maxLength: 20, type: "tel", isOptional: true },
  { name: "note", label: "Observação", maxLength: 500, isOptional: true },
];
const CATEGORY_FIELDS: FieldDef[] = [{ name: "name", label: "Nome", maxLength: 80 }];

/** Cria ou altera um cadastro simples das contas a pagar. */
function RegisterDialog({
  path,
  fields,
  newLabel,
  editTitle,
  description,
  item,
}: {
  path: string;
  fields: FieldDef[];
  newLabel: string;
  editTitle: string;
  description: string;
  item?: { id: string; name: string; is_active: boolean; values: Record<string, string> };
}) {
  const { run, pending, error, setError } = useAction();
  const [open, setOpen] = useState(false);

  function toggle(value: boolean) {
    setOpen(value);
    setError(null);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const body = {
      ...Object.fromEntries(fields.map((f) => [f.name, String(form.get(f.name) ?? "").trim()])),
      is_active: form.get("active") === "on",
    };
    const result = await run(() =>
      item ? bff("PUT", `${path}/${item.id}`, body) : bff("POST", path, body),
    );
    if (result.ok) setOpen(false);
  }

  return (
    <Dialog open={open} onOpenChange={toggle}>
      {item ? (
        <Button
          variant="ghost"
          size="sm"
          aria-label={`Editar ${item.name}`}
          onClick={() => toggle(true)}
        >
          <Pencil aria-hidden="true" />
        </Button>
      ) : (
        <Button onClick={() => toggle(true)}>
          <Plus aria-hidden="true" />
          {newLabel}
        </Button>
      )}
      <DialogContent className="max-h-[calc(100dvh-2rem)] overflow-y-auto">
        <DialogTitle>{item ? editTitle : newLabel}</DialogTitle>
        <DialogDescription>{description}</DialogDescription>
        <form onSubmit={submit} noValidate className="flex flex-col gap-4">
          {error ? (
            <InlineAlert tone="danger" title="Não foi possível salvar">
              {error.detail}
            </InlineAlert>
          ) : null}
          {fields.map((f) => {
            const message = error?.fieldErrors[f.name];
            return (
              <Field
                key={f.name}
                id={`${path}-${f.name}-${item?.id ?? "novo"}`.replaceAll("/", "-")}
                label={f.label}
                optional={f.isOptional ?? false}
                {...(message ? { error: message } : {})}
              >
                {(c) => (
                  <Input
                    {...c}
                    name={f.name}
                    type={f.type ?? "text"}
                    defaultValue={item?.values[f.name]}
                    maxLength={f.maxLength}
                    autoComplete="off"
                  />
                )}
              </Field>
            );
          })}
          <label className="flex min-h-11 items-center gap-2 text-sm">
            <input
              type="checkbox"
              name="active"
              className="size-4"
              defaultChecked={item?.is_active ?? true}
            />
            Disponível para novas contas
          </label>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => toggle(false)}>
              Voltar
            </Button>
            <Button type="submit" loading={pending}>
              Salvar
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

const Active = ({ value }: { value: boolean }) => (
  <StatusBadge tone={value ? "success" : "neutral"}>{value ? "Ativo" : "Inativo"}</StatusBadge>
);

function Layout({ action, children }: { action: ReactNode; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-4">
      {action ? <div className="self-end">{action}</div> : null}
      {children}
    </div>
  );
}

/** Fornecedores e prestadores da escola. Dados bancários não são guardados (ADR-0052). */
export function Suppliers({ items, canManage }: { items: Supplier[]; canManage: boolean }) {
  const form = {
    path: "finance/suppliers",
    fields: SUPPLIER_FIELDS,
    newLabel: "Novo fornecedor",
    editTitle: "Editar fornecedor",
    description: "Vale para todas as unidades. Não anote senhas nem dados bancários.",
  };
  return (
    <Layout action={canManage ? <RegisterDialog {...form} /> : null}>
      {items.length === 0 ? (
        <EmptyState
          title="Nenhum fornecedor"
          description="Cadastre quem a escola paga: empresas, concessionárias e prestadores."
        />
      ) : (
        <Table caption="Fornecedores">
          <THead>
            <tr>
              <Th>Nome</Th>
              <Th>CNPJ ou CPF</Th>
              <Th>Contato</Th>
              <Th>Situação</Th>
              {canManage ? <Th>Ações</Th> : null}
            </tr>
          </THead>
          <TBody>
            {items.map((s) => (
              <tr key={s.id}>
                <Td className="min-w-48">
                  <span className="font-medium">{s.name}</span>
                  {s.note ? <span className="text-text-muted block text-xs">{s.note}</span> : null}
                </Td>
                <Td className="whitespace-nowrap">
                  {s.document ? formatDocument(s.document) : "Não informado"}
                </Td>
                <Td>
                  {s.email || s.phone ? (
                    <>
                      {s.email ? <span className="block">{s.email}</span> : null}
                      {s.phone ? <span className="block">{s.phone}</span> : null}
                    </>
                  ) : (
                    "Não informado"
                  )}
                </Td>
                <Td>
                  <Active value={s.is_active ?? true} />
                </Td>
                {canManage ? (
                  <Td>
                    <RegisterDialog
                      {...form}
                      item={{
                        id: s.id,
                        name: s.name,
                        is_active: s.is_active ?? true,
                        values: {
                          name: s.name,
                          document: s.document ? formatDocument(s.document) : "",
                          email: s.email ?? "",
                          phone: s.phone ?? "",
                          note: s.note ?? "",
                        },
                      }}
                    />
                  </Td>
                ) : null}
              </tr>
            ))}
          </TBody>
        </Table>
      )}
    </Layout>
  );
}

/** Categorias de despesa, usadas no fluxo de caixa. */
export function ExpenseCategories({
  items,
  canManage,
}: {
  items: ExpenseCategory[];
  canManage: boolean;
}) {
  const form = {
    path: "finance/expense-categories",
    fields: CATEGORY_FIELDS,
    newLabel: "Nova categoria",
    editTitle: "Editar categoria",
    description: "Vale para todas as unidades e agrupa as despesas no fluxo de caixa.",
  };
  return (
    <Layout action={canManage ? <RegisterDialog {...form} /> : null}>
      {items.length === 0 ? (
        <EmptyState
          title="Nenhuma categoria"
          description="Crie as que a escola usa, como Aluguel, Energia ou Material de limpeza."
        />
      ) : (
        <Table caption="Categorias de despesa">
          <THead>
            <tr>
              <Th>Nome</Th>
              <Th>Situação</Th>
              {canManage ? <Th>Ações</Th> : null}
            </tr>
          </THead>
          <TBody>
            {items.map((x) => (
              <tr key={x.id}>
                <Td className="font-medium">{x.name}</Td>
                <Td>
                  <Active value={x.is_active ?? true} />
                </Td>
                {canManage ? (
                  <Td>
                    <RegisterDialog
                      {...form}
                      item={{
                        id: x.id,
                        name: x.name,
                        is_active: x.is_active ?? true,
                        values: { name: x.name },
                      }}
                    />
                  </Td>
                ) : null}
              </tr>
            ))}
          </TBody>
        </Table>
      )}
    </Layout>
  );
}
