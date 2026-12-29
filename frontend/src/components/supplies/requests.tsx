"use client";

import { PackageCheck, PackagePlus, Plus, Trash2, X } from "lucide-react";
import { useState } from "react";

import { FormDialog, text } from "@/components/supplies/form-dialog";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { moneyInput } from "@/lib/finance";
import { formatDateTime } from "@/lib/format";
import {
  formatQuantity,
  MAX_REQUEST_ITEMS,
  MEASURES,
  quantityField,
  REQUEST_STATUS,
  type StockLocation,
  type SupplyRequest,
  type SupplyRequestOptions,
} from "@/lib/supplies";

/** Pede material ao almoxarifado da unidade. O pedido não reserva saldo. */
export function RequestDialog({ options }: { options: SupplyRequestOptions }) {
  const [lines, setLines] = useState([{ key: 0, item: "" }]);
  const isReady = options.units.length > 0 && options.items.length > 0;

  return (
    <FormDialog
      trigger={(open) => (
        <Button onClick={open}>
          <PackagePlus aria-hidden="true" />
          Pedir material
        </Button>
      )}
      title="Pedir material"
      description="O almoxarifado recebe o pedido e entrega o que houver em estoque."
      submitLabel="Enviar pedido"
      disabled={!isReady}
      onOpen={() => setLines([{ key: 0, item: "" }])}
      onSubmit={(form) =>
        bff("POST", "supplies/my-requests", {
          unit_id: text(form, "unit"),
          purpose: text(form, "purpose"),
          items: lines
            .filter((x) => x.item)
            .map((x) => ({
              item_id: x.item,
              quantity: moneyInput(text(form, `quantity-${x.key}`)) || "0",
            })),
        })
      }
    >
      {(err) => (
        <>
          {isReady ? null : (
            <InlineAlert tone="info" title="O almoxarifado ainda não está pronto">
              A Secretaria precisa cadastrar os itens e um local na sua unidade.
            </InlineAlert>
          )}
          {options.units.length === 1 ? (
            <input type="hidden" name="unit" value={options.units[0]!.id} />
          ) : (
            <Field id="request-unit" label="Unidade" {...err("unit_id")}>
              {(c) => (
                <Select {...c} name="unit" defaultValue="">
                  <option value="">Selecione</option>
                  {options.units.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.name}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
          )}
          <Field id="request-purpose" label="Para que será usado" {...err("purpose")}>
            {(c) => <Input {...c} name="purpose" maxLength={200} autoComplete="off" />}
          </Field>
          <fieldset className="flex flex-col gap-3">
            <legend className="mb-2 text-sm font-medium">Itens</legend>
            {lines.map((line, i) => {
              const item = options.items.find((x) => x.id === line.item);
              return (
                <div key={line.key} className="flex items-end gap-2">
                  <Field
                    id={`request-item-${line.key}`}
                    label={`Item ${i + 1}`}
                    className="min-w-0 flex-1"
                  >
                    {(c) => (
                      <Select
                        {...c}
                        value={line.item}
                        onChange={(e) =>
                          setLines(
                            lines.map((x) =>
                              x.key === line.key ? { ...x, item: e.target.value } : x,
                            ),
                          )
                        }
                      >
                        <option value="">Selecione</option>
                        {options.items
                          .filter(
                            (x) =>
                              x.id === line.item || !lines.some((other) => other.item === x.id),
                          )
                          .map((x) => (
                            <option key={x.id} value={x.id}>
                              {x.name}
                            </option>
                          ))}
                      </Select>
                    )}
                  </Field>
                  <Field
                    id={`request-quantity-${line.key}`}
                    label={item ? MEASURES[item.measure].many : "Quantidade"}
                    className="w-28 first-letter:uppercase"
                  >
                    {(c) => (
                      <Input
                        {...c}
                        name={`quantity-${line.key}`}
                        aria-label={`Quantidade do item ${i + 1}`}
                        inputMode="decimal"
                        autoComplete="off"
                      />
                    )}
                  </Field>
                  {lines.length > 1 ? (
                    <Button
                      variant="ghost"
                      aria-label={`Retirar o item ${i + 1}`}
                      onClick={() => setLines(lines.filter((x) => x.key !== line.key))}
                    >
                      <Trash2 aria-hidden="true" />
                    </Button>
                  ) : null}
                </div>
              );
            })}
            {err("items").error ? (
              <p className="text-danger text-sm" role="alert">
                {err("items").error}
              </p>
            ) : null}
            {lines.length < Math.min(MAX_REQUEST_ITEMS, options.items.length) ? (
              <Button
                variant="secondary"
                className="self-start"
                onClick={() =>
                  setLines([...lines, { key: Math.max(...lines.map((x) => x.key)) + 1, item: "" }])
                }
              >
                <Plus aria-hidden="true" />
                Outro item
              </Button>
            ) : null}
          </fieldset>
        </>
      )}
    </FormDialog>
  );
}

const requestName = (x: SupplyRequest) => `${x.purpose}, de ${x.requested_by_name}`;

function DeliverDialog({
  item,
  locations,
}: {
  item: SupplyRequest;
  locations: readonly StockLocation[];
}) {
  const places = locations.filter((x) => x.is_active && x.unit_id === item.unit_id);
  return (
    <FormDialog
      trigger={(open) => (
        <Button size="sm" aria-label={`Entregar: ${requestName(item)}`} onClick={open}>
          <PackageCheck aria-hidden="true" />
          Entregar
        </Button>
      )}
      title="Entregar material"
      description="A entrega baixa o estoque e encerra a requisição. O que faltar precisa ser pedido de novo."
      submitLabel="Confirmar entrega"
      onSubmit={(form) =>
        bff("POST", `supplies/requests/${item.id}/deliver`, {
          location_id: text(form, "location"),
          items: item.items.map((x) => ({
            id: x.id,
            quantity: moneyInput(text(form, x.id)) || "0",
          })),
        })
      }
    >
      {(err) => (
        <>
          <Field id={`deliver-location-${item.id}`} label="Sai de" {...err("location_id")}>
            {(c) => (
              <Select
                {...c}
                name="location"
                defaultValue={places.length === 1 ? places[0]!.id : ""}
              >
                <option value="">Selecione</option>
                {places.map((x) => (
                  <option key={x.id} value={x.id}>
                    {x.name}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          {item.items.map((x) => (
            <Field
              key={x.id}
              id={`deliver-${x.id}`}
              label={x.item_name}
              hint={`Pedido: ${formatQuantity(x.quantity, x.measure)}.`}
            >
              {(c) => (
                <Input
                  {...c}
                  name={x.id}
                  inputMode="decimal"
                  autoComplete="off"
                  defaultValue={quantityField(x.quantity)}
                />
              )}
            </Field>
          ))}
          {err("items").error ? (
            <p className="text-danger text-sm" role="alert">
              {err("items").error}
            </p>
          ) : null}
        </>
      )}
    </FormDialog>
  );
}

function RejectDialog({ item }: { item: SupplyRequest }) {
  return (
    <FormDialog
      trigger={(open) => (
        <Button
          size="sm"
          variant="secondary"
          aria-label={`Recusar: ${requestName(item)}`}
          onClick={open}
        >
          <X aria-hidden="true" />
          Recusar
        </Button>
      )}
      title="Recusar requisição"
      description={`${requestName(item)}. Quem pediu vê o motivo.`}
      submitLabel="Recusar"
      onSubmit={(form) =>
        bff("POST", `supplies/requests/${item.id}/reject`, { reason: text(form, "reason") })
      }
    >
      {(err) => (
        <Field id={`reject-${item.id}`} label="Motivo" {...err("reason")}>
          {(c) => <Input {...c} name="reason" maxLength={500} autoComplete="off" />}
        </Field>
      )}
    </FormDialog>
  );
}

function CancelButton({ item }: { item: SupplyRequest }) {
  const { run, pending, error, setError } = useAction();
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button
        size="sm"
        variant="secondary"
        aria-label={`Desistir do pedido: ${item.purpose}`}
        onClick={() => {
          setError(null);
          setOpen(true);
        }}
      >
        <X aria-hidden="true" />
        Desistir
      </Button>
      <ConfirmDialog
        open={open}
        onOpenChange={setOpen}
        title="Desistir do pedido"
        consequence={`${item.purpose}. O almoxarifado deixa de ver o pedido como pendente.`}
        confirmLabel="Desistir"
        cancelLabel="Voltar"
        destructive
        loading={pending}
        onConfirm={() =>
          void run(() => bff("POST", `supplies/my-requests/${item.id}/cancel`)).then((r) => {
            if (r.ok) setOpen(false);
          })
        }
      >
        {error ? (
          <InlineAlert tone="danger" title="Não foi possível concluir">
            {error.detail}
          </InlineAlert>
        ) : null}
      </ConfirmDialog>
    </>
  );
}

/** Requisições. Com `locations`, quem gere o estoque entrega ou recusa; sem, são os pedidos da própria pessoa. */
export function RequestList({
  items,
  locations,
}: {
  items: readonly SupplyRequest[];
  locations?: readonly StockLocation[];
}) {
  return (
    <ul className="flex flex-col gap-3">
      {items.map((x) => {
        const status = REQUEST_STATUS[x.status];
        const canDecide = locations !== undefined && x.can_decide;
        const canCancel = locations === undefined && x.can_cancel;
        return (
          <li key={x.id} className="border-border bg-surface rounded-md border p-4">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div className="min-w-0">
                <h2 className="font-medium">{x.purpose}</h2>
                <p className="text-text-muted text-sm">
                  {locations ? `${x.requested_by_name}, ` : ""}
                  {x.unit_name}, {formatDateTime(x.created_at)}
                </p>
              </div>
              <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
            </div>
            <ul className="mt-3 flex flex-col gap-1 text-sm">
              {x.items.map((i) => (
                <li key={i.id} className="flex justify-between gap-4">
                  <span>{i.item_name}</span>
                  <span className="text-right whitespace-nowrap tabular-nums">
                    {x.status === "delivered" && i.delivered !== i.quantity
                      ? `${formatQuantity(i.delivered, i.measure)} de ${formatQuantity(i.quantity, i.measure)}`
                      : formatQuantity(i.quantity, i.measure)}
                  </span>
                </li>
              ))}
            </ul>
            {x.decided_by_name && x.status !== "cancelled" ? (
              <p className="text-text-muted mt-3 text-sm">
                {status.label} por {x.decided_by_name}, {formatDateTime(x.decided_at)}
                {x.reason ? `. Motivo: ${x.reason}` : ""}
              </p>
            ) : null}
            {canDecide || canCancel ? (
              <div className="mt-3 flex gap-2">
                {canDecide ? (
                  <>
                    <DeliverDialog item={x} locations={locations} />
                    <RejectDialog item={x} />
                  </>
                ) : (
                  <CancelButton item={x} />
                )}
              </div>
            ) : null}
          </li>
        );
      })}
    </ul>
  );
}
