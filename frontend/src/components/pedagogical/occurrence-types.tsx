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
import { SEVERITIES, severityLabel, type OccurrenceType } from "@/lib/occurrences";

function TypeDialog({ item }: { item?: OccurrenceType }) {
  const { run, pending, error, setError } = useAction();
  const [open, setOpen] = useState(false);
  const nameError = error?.fieldErrors["name"];

  function toggle(value: boolean) {
    setOpen(value);
    setError(null);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const body = {
      name: String(form.get("name") ?? "").trim(),
      severity: String(form.get("severity")),
      is_active: form.get("active") === "on",
    };
    const path = "pedagogical/occurrence-types";
    const result = await run(() =>
      item ? bff("PUT", `${path}/${item.id}`, body) : bff("POST", path, body),
    );
    if (result.ok) toggle(false);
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
        <Button className="self-end" onClick={() => toggle(true)}>
          <Plus aria-hidden="true" />
          Novo tipo
        </Button>
      )}
      <DialogContent>
        <DialogTitle>{item ? "Editar tipo" : "Novo tipo"}</DialogTitle>
        <DialogDescription>
          Vale para todas as unidades. A família lê o nome do tipo no portal.
        </DialogDescription>
        <form onSubmit={submit} noValidate className="flex flex-col gap-4">
          {error ? (
            <InlineAlert tone="danger" title="Não foi possível salvar">
              {error.detail}
            </InlineAlert>
          ) : null}
          <Field id="type-name" label="Nome" {...(nameError ? { error: nameError } : {})}>
            {(c) => (
              <Input
                {...c}
                name="name"
                maxLength={80}
                defaultValue={item?.name}
                autoComplete="off"
              />
            )}
          </Field>
          <Field id="type-severity" label="Gravidade" hint="Uso interno, para a escola priorizar.">
            {(c) => (
              <Select {...c} name="severity" defaultValue={item?.severity ?? "light"}>
                {SEVERITIES.map((s) => (
                  <option key={s.value} value={s.value}>
                    {s.label}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <label className="flex min-h-11 items-center gap-2 text-sm">
            <input
              type="checkbox"
              name="active"
              className="size-4"
              defaultChecked={item?.is_active ?? true}
            />
            Disponível para novos registros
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

/** Tipos de ocorrência da escola. Nenhum vem pronto: dependem do regimento. */
export function OccurrenceTypes({ items }: { items: OccurrenceType[] }) {
  return (
    <div className="flex flex-col gap-4">
      <TypeDialog />
      {items.length === 0 ? (
        <EmptyState
          title="Nenhum tipo"
          description="Crie os que o regimento da escola prevê, como Atraso ou Conflito entre alunos."
        />
      ) : (
        <Table caption="Tipos de ocorrência">
          <THead>
            <tr>
              <Th>Nome</Th>
              <Th>Gravidade</Th>
              <Th>Situação</Th>
              <Th>Ações</Th>
            </tr>
          </THead>
          <TBody>
            {items.map((t) => (
              <tr key={t.id}>
                <Td className="font-medium">{t.name}</Td>
                <Td>{severityLabel(t.severity)}</Td>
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
