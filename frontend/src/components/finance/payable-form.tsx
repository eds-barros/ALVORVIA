"use client";

import { Pencil, Plus } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { moneyField, moneyInput } from "@/lib/finance";
import { formatMoney } from "@/lib/format";
import {
  MAX_SERIES,
  payableLabel,
  SERIES_MODES,
  type Payable,
  type PayableOptions,
} from "@/lib/payables";

type Option = { id: string; name: string };

/** Cadastro desativado some das opções, mas a conta que já o usa precisa continuar mostrando-o. */
const withCurrent = (options: readonly Option[], id?: string, name?: string): Option[] =>
  !id || options.some((o) => o.id === id) ? [...options] : [{ id, name: name ?? "" }, ...options];

/** Lança uma conta (ou uma série mensal) ou altera uma conta ainda não paga (RF-FIN-010). */
export function PayableDialog({ options, item }: { options: PayableOptions; item?: Payable }) {
  const { run, pending, error, setError } = useAction();
  const [open, setOpen] = useState(false);
  const [unit, setUnit] = useState("");
  const [count, setCount] = useState("1");
  const id = item?.id ?? "nova";
  const units = withCurrent(options.units, item?.unit_id, item?.unit_name);
  const suppliers = withCurrent(options.suppliers, item?.supplier_id, item?.supplier_name);
  const categories = withCurrent(options.categories, item?.category_id, item?.category_name);
  const limit = options.units.find((u) => u.id === unit)?.approval_limit;
  const isDuplicate = error?.code === "duplicate_document";
  const missing = [
    options.suppliers.length === 0 ? "um fornecedor" : "",
    options.categories.length === 0 ? "uma categoria" : "",
  ].filter(Boolean);
  const err = (name: string) => {
    const message = error?.fieldErrors[name];
    return message ? { error: message } : {};
  };

  function toggle(value: boolean) {
    setOpen(value);
    setError(null);
    setUnit(item?.unit_id ?? (options.units.length === 1 ? options.units[0]!.id : ""));
    setCount("1");
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const text = (name: string) => String(form.get(name) ?? "").trim();
    const body = {
      unit_id: unit,
      supplier_id: text("supplier"),
      category_id: text("category"),
      description: text("description"),
      document_number: text("document"),
      due_date: text("due"),
      competence: text("competence") ? `${text("competence")}-01` : null,
      amount: moneyInput(text("amount")),
      confirm_duplicate: form.get("duplicate") === "on",
    };
    const result = await run(() =>
      item
        ? bff("PUT", `finance/payables/${item.id}`, body)
        : bff("POST", "finance/payables", {
            ...body,
            count: Number(count),
            mode: text("mode") || "repeat",
          }),
    );
    if (result.ok) setOpen(false);
  }

  const select = (
    name: string,
    label: string,
    field: string,
    list: readonly Option[],
    current?: string,
  ) => (
    <Field id={`payable-${name}-${id}`} label={label} {...err(field)}>
      {(c) => (
        <Select {...c} name={name} defaultValue={current ?? ""} required>
          <option value="">Selecione</option>
          {list.map((o) => (
            <option key={o.id} value={o.id}>
              {o.name}
            </option>
          ))}
        </Select>
      )}
    </Field>
  );

  return (
    <Dialog open={open} onOpenChange={toggle}>
      {item ? (
        <Button
          variant="ghost"
          size="sm"
          aria-label={`Editar ${payableLabel(item)}`}
          title="Editar"
          onClick={() => toggle(true)}
        >
          <Pencil aria-hidden="true" />
        </Button>
      ) : (
        <Button onClick={() => toggle(true)}>
          <Plus aria-hidden="true" />
          Nova conta
        </Button>
      )}
      <DialogContent className="max-h-[calc(100dvh-2rem)] max-w-2xl overflow-y-auto">
        <DialogTitle>{item ? "Editar conta" : "Nova conta a pagar"}</DialogTitle>
        <DialogDescription>
          {limit
            ? `Quando o total passa de ${formatMoney(limit)}, a Direção precisa aprovar antes do pagamento.`
            : "Contas de valor alto precisam da aprovação da Direção antes do pagamento."}
        </DialogDescription>
        {!item && missing.length > 0 ? (
          <InlineAlert tone="info" title={`Cadastre antes ${missing.join(" e ")}`}>
            Os cadastros ficam nos botões no alto desta tela.
          </InlineAlert>
        ) : null}
        <form onSubmit={submit} noValidate className="flex flex-col gap-4">
          {error ? (
            <InlineAlert tone={isDuplicate ? "warning" : "danger"} title="A conta não foi salva">
              {error.detail}
            </InlineAlert>
          ) : null}
          {isDuplicate ? (
            <label className="flex min-h-11 items-center gap-2 text-sm">
              <input type="checkbox" name="duplicate" className="size-4" />É outra conta com o mesmo
              número: salvar mesmo assim
            </label>
          ) : null}
          <Field id={`payable-description-${id}`} label="Descrição" {...err("description")}>
            {(c) => (
              <Input
                {...c}
                name="description"
                defaultValue={item?.description}
                maxLength={200}
                autoComplete="off"
              />
            )}
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            {select("supplier", "Fornecedor", "supplier_id", suppliers, item?.supplier_id)}
            {select("category", "Categoria", "category_id", categories, item?.category_id)}
            <Field id={`payable-unit-${id}`} label="Unidade" {...err("unit_id")}>
              {(c) => (
                <Select {...c} value={unit} onChange={(e) => setUnit(e.target.value)}>
                  <option value="">Selecione</option>
                  {units.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.name}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
            <Field
              id={`payable-document-${id}`}
              label="Número da nota ou do boleto"
              optional
              {...err("document_number")}
            >
              {(c) => (
                <Input
                  {...c}
                  name="document"
                  defaultValue={item?.document_number}
                  maxLength={60}
                  autoComplete="off"
                />
              )}
            </Field>
            <Field id={`payable-amount-${id}`} label="Valor (R$)" {...err("amount")}>
              {(c) => (
                <Input
                  {...c}
                  name="amount"
                  inputMode="decimal"
                  autoComplete="off"
                  defaultValue={moneyField(item?.amount)}
                />
              )}
            </Field>
            <Field
              id={`payable-due-${id}`}
              label={item || count === "1" ? "Vencimento" : "Primeiro vencimento"}
              {...err("due_date")}
            >
              {(c) => <Input {...c} name="due" type="date" defaultValue={item?.due_date} />}
            </Field>
            <Field
              id={`payable-competence-${id}`}
              label="Mês da despesa"
              hint="Vazio: o mês do vencimento."
              optional
              {...err("competence")}
            >
              {(c) => (
                <Input
                  {...c}
                  name="competence"
                  type="month"
                  defaultValue={item?.competence.slice(0, 7)}
                />
              )}
            </Field>
            {item ? null : (
              <Field
                id="payable-count"
                label="Quantos meses"
                hint="1 para uma conta só."
                {...err("count")}
              >
                {(c) => (
                  <Input
                    {...c}
                    type="number"
                    min={1}
                    max={MAX_SERIES}
                    value={count}
                    onChange={(e) => setCount(e.target.value)}
                  />
                )}
              </Field>
            )}
          </div>
          {!item && Number(count) > 1 ? (
            <Field id="payable-mode" label="Como lançar os meses" {...err("mode")}>
              {(c) => (
                <Select {...c} name="mode" defaultValue="repeat">
                  {SERIES_MODES.map((m) => (
                    <option key={m.value} value={m.value}>
                      {m.label}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
          ) : null}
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
