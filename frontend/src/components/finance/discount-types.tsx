"use client";

import { Pencil, Plus } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import {
  DISCOUNT_KINDS,
  formatPercent,
  moneyField,
  moneyInput,
  type DiscountType,
} from "@/lib/finance";

function TypeDialog({ item }: { item?: DiscountType }) {
  const { run, pending, error, setError } = useAction();
  const [open, setOpen] = useState(false);
  const id = item?.id ?? "novo";
  const err = (name: string) => {
    const message = error?.fieldErrors[name];
    return message ? { error: message } : {};
  };

  function toggle(value: boolean) {
    setOpen(value);
    setError(null);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const body = {
      name: String(form.get("name")).trim(),
      kind: form.get("kind"),
      default_percent: moneyInput(String(form.get("percent"))),
      is_active: form.get("active") === "on",
    };
    const result = await run(() =>
      item
        ? bff("PUT", `finance/discount-types/${item.id}`, body)
        : bff("POST", "finance/discount-types", body),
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
          Novo tipo
        </Button>
      )}
      <DialogContent>
        <DialogTitle>{item ? "Editar tipo de desconto" : "Novo tipo de desconto"}</DialogTitle>
        <DialogDescription>
          O percentual é uma sugestão e pode mudar em cada concessão. O que já foi concedido não
          muda.
        </DialogDescription>
        <form onSubmit={submit} noValidate className="flex flex-col gap-4">
          {error ? (
            <InlineAlert tone="danger" title="Não foi possível salvar">
              {error.detail}
            </InlineAlert>
          ) : null}
          <Field id={`type-name-${id}`} label="Nome" {...err("name")}>
            {(c) => (
              <Input
                {...c}
                name="name"
                defaultValue={item?.name}
                maxLength={80}
                autoComplete="off"
              />
            )}
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field id={`type-kind-${id}`} label="Categoria" {...err("kind")}>
              {(c) => (
                <Select {...c} name="kind" defaultValue={item?.kind}>
                  {DISCOUNT_KINDS.map((k) => (
                    <option key={k.value} value={k.value}>
                      {k.label}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
            <Field
              id={`type-percent-${id}`}
              label="Percentual sugerido (%)"
              {...err("default_percent")}
            >
              {(c) => (
                <Input
                  {...c}
                  name="percent"
                  inputMode="decimal"
                  autoComplete="off"
                  defaultValue={moneyField(item?.default_percent)}
                />
              )}
            </Field>
          </div>
          <label className="flex min-h-11 items-center gap-2 text-sm">
            <input
              type="checkbox"
              name="active"
              className="size-4"
              defaultChecked={item?.is_active ?? true}
            />
            Ativo: disponível para novas concessões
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

/** Tipos de bolsa e desconto (RF-FIN-003). */
export function DiscountTypes({ items }: { items: DiscountType[] }) {
  return (
    <div className="flex flex-col gap-4">
      <div className="self-end">
        <TypeDialog />
      </div>
      {items.length === 0 ? (
        <EmptyState
          title="Nenhum tipo de desconto"
          description="Crie os tipos que a escola usa, como Bolsa social, Irmãos ou Convênio."
        />
      ) : (
        <Table caption="Tipos de desconto">
          <THead>
            <tr>
              <Th>Nome</Th>
              <Th>Categoria</Th>
              <Th>Percentual sugerido</Th>
              <Th>Situação</Th>
              <Th>Ações</Th>
            </tr>
          </THead>
          <TBody>
            {items.map((t) => (
              <tr key={t.id}>
                <Td>{t.name}</Td>
                <Td>{DISCOUNT_KINDS.find((k) => k.value === t.kind)?.label}</Td>
                <Td>{formatPercent(t.default_percent)}</Td>
                <Td>
                  <StatusBadge tone={t.is_active ? "success" : "neutral"}>
                    {t.is_active ? "Ativo" : "Inativo"}
                  </StatusBadge>
                </Td>
                <Td>
                  <TypeDialog item={t} />
                </Td>
              </tr>
            ))}
          </TBody>
        </Table>
      )}
    </div>
  );
}
