"use client";

import { Pencil, Plus } from "lucide-react";
import type { ReactNode } from "react";

import { FormDialog, text } from "@/components/supplies/form-dialog";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import { bff } from "@/lib/client/bff";
import { MEASURES, type StockItem, type StockLocation } from "@/lib/supplies";

const Active = ({ value }: { value: boolean }) => (
  <StatusBadge tone={value ? "success" : "neutral"}>{value ? "Ativo" : "Inativo"}</StatusBadge>
);

function ActiveField({ checked, error }: { checked: boolean; error?: string }) {
  return (
    <div>
      <label className="flex min-h-11 items-center gap-2 text-sm">
        <input type="checkbox" name="active" className="size-4" defaultChecked={checked} />
        Ativo
      </label>
      {error ? <p className="text-danger text-sm">{error}</p> : null}
    </div>
  );
}

const openButton = (label: string, name?: string) =>
  function Trigger(open: () => void) {
    return name ? (
      <Button variant="ghost" size="sm" aria-label={`Editar ${name}`} onClick={open}>
        <Pencil aria-hidden="true" />
      </Button>
    ) : (
      <Button onClick={open}>
        <Plus aria-hidden="true" />
        {label}
      </Button>
    );
  };

function ItemDialog({ item }: { item?: StockItem }) {
  const id = item?.id ?? "novo";
  return (
    <FormDialog
      trigger={openButton("Novo item", item?.name)}
      title={item ? "Editar item" : "Novo item"}
      description="Vale para todas as unidades. O saldo é de cada local."
      onSubmit={(form) => {
        const body = {
          name: text(form, "name"),
          category: text(form, "category"),
          measure: text(form, "measure"),
          is_active: form.get("active") === "on",
        };
        return item
          ? bff("PUT", `supplies/items/${item.id}`, body)
          : bff("POST", "supplies/items", body);
      }}
    >
      {(err) => (
        <>
          <Field id={`item-name-${id}`} label="Nome" {...err("name")}>
            {(c) => (
              <Input
                {...c}
                name="name"
                defaultValue={item?.name}
                maxLength={120}
                autoComplete="off"
              />
            )}
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field id={`item-measure-${id}`} label="Unidade de medida" {...err("measure")}>
              {(c) => (
                <Select {...c} name="measure" defaultValue={item?.measure ?? "unit"}>
                  {Object.entries(MEASURES).map(([value, m]) => (
                    <option key={value} value={value}>
                      {m.label}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
            <Field
              id={`item-category-${id}`}
              label="Categoria"
              hint="Ex.: Limpeza, Papelaria."
              optional
              {...err("category")}
            >
              {(c) => (
                <Input
                  {...c}
                  name="category"
                  defaultValue={item?.category}
                  maxLength={60}
                  autoComplete="off"
                />
              )}
            </Field>
          </div>
          <ActiveField checked={item?.is_active ?? true} {...err("is_active")} />
        </>
      )}
    </FormDialog>
  );
}

function LocationDialog({
  item,
  units,
}: {
  item?: StockLocation;
  units: { id: string; name: string }[];
}) {
  const id = item?.id ?? "novo";
  return (
    <FormDialog
      trigger={openButton("Novo local", item?.name)}
      title={item ? "Editar local" : "Novo local"}
      description="Onde o material fica guardado, como o almoxarifado ou o depósito da limpeza."
      onSubmit={(form) => {
        const body = {
          unit_id: item?.unit_id ?? text(form, "unit"),
          name: text(form, "name"),
          is_active: form.get("active") === "on",
        };
        return item
          ? bff("PUT", `supplies/locations/${item.id}`, body)
          : bff("POST", "supplies/locations", body);
      }}
    >
      {(err) => (
        <>
          <Field id={`location-name-${id}`} label="Nome" {...err("name")}>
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
          {item ? null : (
            <Field id="location-unit" label="Unidade" {...err("unit_id")}>
              {(c) => (
                <Select {...c} name="unit" defaultValue={units.length === 1 ? units[0]!.id : ""}>
                  <option value="">Selecione</option>
                  {units.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.name}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
          )}
          <ActiveField checked={item?.is_active ?? true} {...err("is_active")} />
        </>
      )}
    </FormDialog>
  );
}

function Layout({ action, children }: { action: ReactNode; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-4">
      {action ? <div className="self-end">{action}</div> : null}
      {children}
    </div>
  );
}

/** Catálogo de itens de consumo da escola. */
export function StockItems({ items, canManage }: { items: StockItem[]; canManage: boolean }) {
  return (
    <Layout action={canManage ? <ItemDialog /> : null}>
      {items.length === 0 ? (
        <EmptyState
          title="Nenhum item"
          description="Cadastre o que a escola guarda e distribui, como papel, giz e material de limpeza."
        />
      ) : (
        <Table caption="Itens do almoxarifado">
          <THead>
            <tr>
              <Th>Item</Th>
              <Th>Medida</Th>
              <Th>Situação</Th>
              {canManage ? <Th>Ações</Th> : null}
            </tr>
          </THead>
          <TBody>
            {items.map((x) => (
              <tr key={x.id}>
                <Td>
                  <span className="font-medium">{x.name}</span>
                  {x.category ? (
                    <span className="text-text-muted block text-xs">{x.category}</span>
                  ) : null}
                </Td>
                <Td>{MEASURES[x.measure].label}</Td>
                <Td>
                  <Active value={x.is_active} />
                </Td>
                {canManage ? (
                  <Td>
                    <ItemDialog item={x} />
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

/** Locais de guarda, por unidade. */
export function StockLocations({
  items,
  units,
  canManage,
}: {
  items: StockLocation[];
  units: { id: string; name: string }[];
  canManage: boolean;
}) {
  return (
    <Layout action={canManage ? <LocationDialog units={units} /> : null}>
      {items.length === 0 ? (
        <EmptyState
          title="Nenhum local"
          description="Cadastre ao menos um local por unidade. Sem ele, ninguém consegue pedir material."
        />
      ) : (
        <Table caption="Locais de estoque">
          <THead>
            <tr>
              <Th>Local</Th>
              <Th>Unidade</Th>
              <Th>Situação</Th>
              {canManage ? <Th>Ações</Th> : null}
            </tr>
          </THead>
          <TBody>
            {items.map((x) => (
              <tr key={x.id}>
                <Td className="font-medium">{x.name}</Td>
                <Td>{x.unit_name}</Td>
                <Td>
                  <Active value={x.is_active} />
                </Td>
                {canManage ? (
                  <Td>
                    <LocationDialog item={x} units={units} />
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
