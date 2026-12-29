"use client";

import { ArrowLeftRight, Gauge } from "lucide-react";
import { useState } from "react";

import { FormDialog, text } from "@/components/supplies/form-dialog";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import { bff } from "@/lib/client/bff";
import { moneyInput } from "@/lib/finance";
import {
  formatQuantity,
  KINDS,
  MEASURES,
  quantityField,
  stockStatus,
  type StockItem,
  type StockLevel,
  type StockLocation,
} from "@/lib/supplies";

type Kind = "entry" | "exit" | "transfer" | "count";

const HELP: Record<Kind, string> = {
  entry: "Material que chegou: compra, doação ou devolução.",
  exit: "Material que saiu sem requisição. Informe para onde foi.",
  transfer: "Muda de local, sem alterar o total da escola.",
  count: "Informe quanto há de fato. O sistema calcula e registra a diferença.",
};

/** Registra um movimento. Aberto por uma linha do estoque, já traz o item e o local. */
export function MovementDialog({
  items,
  locations,
  level,
}: {
  items: readonly StockItem[];
  locations: readonly StockLocation[];
  level?: StockLevel;
}) {
  const [kind, setKind] = useState<Kind>("entry");
  const [itemId, setItemId] = useState("");
  const [place, setPlace] = useState("");
  const active = locations.filter((x) => x.is_active);
  const kinds: Kind[] = level
    ? ["entry", "exit", "transfer", "count"]
    : ["entry", "exit", "transfer"];
  const item = level?.item ?? items.find((x) => x.id === itemId);
  const id = level?.id ?? "novo";
  const several = new Set(active.map((x) => x.unit_id)).size > 1;
  const placeName = (x: StockLocation) => (several ? `${x.name}, ${x.unit_name}` : x.name);
  const isReady = items.some((x) => x.is_active) && active.length > 0;

  return (
    <FormDialog
      trigger={(open) =>
        level ? (
          <Button
            variant="ghost"
            size="sm"
            aria-label={`Movimentar ${level.item.name}, ${level.location_name}`}
            title="Movimentar"
            onClick={open}
          >
            <ArrowLeftRight aria-hidden="true" />
          </Button>
        ) : (
          <Button onClick={open}>
            <ArrowLeftRight aria-hidden="true" />
            Registrar movimento
          </Button>
        )
      }
      title={level ? `Movimentar ${level.item.name}` : "Registrar movimento"}
      description={
        level
          ? `${level.location_name}: ${formatQuantity(level.quantity, level.item.measure)}. O movimento não pode ser apagado.`
          : "O movimento não pode ser apagado. Um engano se corrige com uma contagem."
      }
      submitLabel="Registrar"
      disabled={!level && !isReady}
      onOpen={() => {
        setKind("entry");
        setItemId("");
        setPlace(level?.location_id ?? (active.length === 1 ? active[0]!.id : ""));
      }}
      onSubmit={(form) => {
        const cost = moneyInput(text(form, "cost"));
        return bff("POST", "supplies/movements", {
          kind,
          item_id: level?.item.id ?? itemId,
          location_id: place,
          target_location_id: text(form, "target") || null,
          quantity: moneyInput(text(form, "quantity")),
          expected_quantity: kind === "count" && level ? level.quantity : null,
          unit_cost: cost || null,
          document_number: text(form, "document"),
          note: text(form, "note"),
        });
      }}
    >
      {(err) => (
        <>
          {!level && !isReady ? (
            <InlineAlert tone="info" title="Cadastre antes um item e um local">
              Os cadastros ficam nos botões no alto desta tela.
            </InlineAlert>
          ) : null}
          <Field id={`move-kind-${id}`} label="Tipo" hint={HELP[kind]} {...err("kind")}>
            {(c) => (
              <Select {...c} value={kind} onChange={(e) => setKind(e.target.value as Kind)}>
                {kinds.map((k) => (
                  <option key={k} value={k}>
                    {KINDS[k]}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          {level ? null : (
            <div className="grid gap-4 sm:grid-cols-2">
              <Field id="move-item" label="Item" {...err("item_id")}>
                {(c) => (
                  <Select {...c} value={itemId} onChange={(e) => setItemId(e.target.value)}>
                    <option value="">Selecione</option>
                    {items
                      .filter((x) => x.is_active)
                      .map((x) => (
                        <option key={x.id} value={x.id}>
                          {x.name}
                        </option>
                      ))}
                  </Select>
                )}
              </Field>
              <Field
                id="move-location"
                label={kind === "transfer" ? "De" : "Local"}
                {...err("location_id")}
              >
                {(c) => (
                  <Select {...c} value={place} onChange={(e) => setPlace(e.target.value)}>
                    <option value="">Selecione</option>
                    {active.map((x) => (
                      <option key={x.id} value={x.id}>
                        {placeName(x)}
                      </option>
                    ))}
                  </Select>
                )}
              </Field>
            </div>
          )}
          {kind === "transfer" ? (
            <Field id={`move-target-${id}`} label="Para" {...err("target_location_id")}>
              {(c) => (
                <Select {...c} name="target" defaultValue="">
                  <option value="">Selecione</option>
                  {active
                    .filter((x) => x.id !== place)
                    .map((x) => (
                      <option key={x.id} value={x.id}>
                        {placeName(x)}
                      </option>
                    ))}
                </Select>
              )}
            </Field>
          ) : null}
          <Field
            id={`move-quantity-${id}`}
            label={
              (kind === "count" ? "Quantidade contada" : "Quantidade") +
              (item ? ` (${MEASURES[item.measure].many})` : "")
            }
            {...err("quantity")}
          >
            {(c) => <Input {...c} name="quantity" inputMode="decimal" autoComplete="off" />}
          </Field>
          {kind === "entry" ? (
            <div className="grid gap-4 sm:grid-cols-2">
              <Field
                id={`move-document-${id}`}
                label="Número da nota"
                optional
                {...err("document_number")}
              >
                {(c) => <Input {...c} name="document" maxLength={60} autoComplete="off" />}
              </Field>
              <Field
                id={`move-cost-${id}`}
                label="Custo por unidade (R$)"
                optional
                {...err("unit_cost")}
              >
                {(c) => <Input {...c} name="cost" inputMode="decimal" autoComplete="off" />}
              </Field>
            </div>
          ) : null}
          <Field
            id={`move-note-${id}`}
            label={
              kind === "exit" ? "Destino" : kind === "count" ? "Motivo do ajuste" : "Observação"
            }
            optional={kind === "entry" || kind === "transfer"}
            {...err("note")}
          >
            {(c) => <Input {...c} name="note" maxLength={300} autoComplete="off" />}
          </Field>
        </>
      )}
    </FormDialog>
  );
}

function MinimumDialog({ level }: { level: StockLevel }) {
  const name = `${level.item.name}, ${level.location_name}`;
  return (
    <FormDialog
      trigger={(open) => (
        <Button
          variant="ghost"
          size="sm"
          aria-label={`Estoque mínimo de ${name}`}
          title="Estoque mínimo"
          onClick={open}
        >
          <Gauge aria-hidden="true" />
        </Button>
      )}
      title="Estoque mínimo"
      description={`${name}. Quando o saldo chega ao mínimo, o item aparece como "Repor".`}
      onSubmit={(form) =>
        bff("PUT", "supplies/stock/minimum", {
          item_id: level.item.id,
          location_id: level.location_id,
          minimum: moneyInput(text(form, "minimum")),
        })
      }
    >
      {(err) => (
        <Field
          id={`minimum-${level.id}`}
          label={`Mínimo (${MEASURES[level.item.measure].many})`}
          hint="Use 0 para não receber o alerta."
          {...err("minimum")}
        >
          {(c) => (
            <Input
              {...c}
              name="minimum"
              inputMode="decimal"
              autoComplete="off"
              defaultValue={quantityField(level.minimum)}
            />
          )}
        </Field>
      )}
    </FormDialog>
  );
}

/** Saldo de cada item em cada local. */
export function StockTable({
  levels,
  items,
  locations,
}: {
  levels: readonly StockLevel[];
  items: readonly StockItem[];
  locations: readonly StockLocation[];
}) {
  const hasActions = levels.some((x) => x.can_manage);
  return (
    <Table caption="Estoque por item e local">
      <THead>
        <tr>
          <Th>Item</Th>
          <Th>Local</Th>
          <Th className="text-right">Saldo</Th>
          <Th className="text-right">Mínimo</Th>
          <Th>Situação</Th>
          {hasActions ? <Th>Ações</Th> : null}
        </tr>
      </THead>
      <TBody>
        {levels.map((x) => {
          const status = stockStatus(x);
          return (
            <tr key={x.id}>
              <Td className="min-w-40">
                <span className="font-medium">{x.item.name}</span>
                {x.item.category ? (
                  <span className="text-text-muted block text-xs">{x.item.category}</span>
                ) : null}
              </Td>
              <Td className="min-w-32">
                {x.location_name}
                <span className="text-text-muted block text-xs">{x.unit_name}</span>
              </Td>
              <Td className="text-right whitespace-nowrap tabular-nums">
                {formatQuantity(x.quantity, x.item.measure)}
              </Td>
              <Td className="text-right whitespace-nowrap tabular-nums">
                {Number(x.minimum) > 0 ? formatQuantity(x.minimum, x.item.measure) : "—"}
              </Td>
              <Td>
                <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
              </Td>
              {hasActions ? (
                <Td>
                  {x.can_manage ? (
                    <div className="flex gap-1">
                      <MovementDialog items={items} locations={locations} level={x} />
                      <MinimumDialog level={x} />
                    </div>
                  ) : null}
                </Td>
              ) : null}
            </tr>
          );
        })}
      </TBody>
    </Table>
  );
}
