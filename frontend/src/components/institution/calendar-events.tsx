"use client";

import { Pencil, Plus, Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";

import { optionalError } from "@/components/access/invite-user-dialog";
import { Button } from "@/components/ui/button";
import {
  ConfirmDialog,
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { formatDate } from "@/lib/format";
import { EVENT_KINDS, eventKindLabel } from "@/lib/institution";

type CalendarEvent = components["schemas"]["Event"];
type UnitOption = components["schemas"]["UnitOption"];

/** Corpo do cadastro de evento a partir do formulário. */
export function eventBody(data: FormData): Record<string, unknown> {
  const start = String(data.get("start_date") ?? "");
  return {
    unit_id: String(data.get("unit_id") ?? ""),
    kind: String(data.get("kind") ?? "event"),
    title: String(data.get("title") ?? "").trim(),
    description: String(data.get("description") ?? "").trim(),
    start_date: start,
    end_date: String(data.get("end_date") ?? "") || start,
    is_public: data.get("is_public") === "on",
  };
}

function effectLabel(event: CalendarEvent): { label: string; tone: "warning" | "success" } | null {
  if (event.suspends_classes) return { label: "Suspende aulas", tone: "warning" };
  if (event.counts_as_school_day) return { label: "Conta como letivo", tone: "success" };
  return null;
}

function EventDialog({
  units,
  initial,
  defaultUnitId,
  onClose,
}: {
  units: readonly UnitOption[];
  initial: CalendarEvent | null;
  defaultUnitId: string;
  onClose: () => void;
}) {
  const { run, pending, error } = useAction();

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const body = eventBody(new FormData(event.currentTarget));
    if (initial) body.academic_period_id = initial.academic_period_id;
    const result = await run(() =>
      initial
        ? bff("PUT", `institution/events/${initial.id}`, body)
        : bff("POST", "institution/events", body),
    );
    if (result.ok) onClose();
  }

  const err = (name: string) => optionalError(error?.fieldErrors[name]);
  return (
    <Dialog open onOpenChange={(value) => (value ? undefined : onClose())}>
      <DialogContent>
        <DialogTitle>{initial ? "Editar evento" : "Novo evento do calendário"}</DialogTitle>
        <DialogDescription>
          Feriados, recessos e dias não letivos são descontados dos dias letivos; dias letivos
          extras são somados.
        </DialogDescription>
        <form onSubmit={onSubmit} noValidate className="grid gap-4 sm:grid-cols-2">
          {error && Object.keys(error.fieldErrors).length === 0 ? (
            <div className="sm:col-span-2">
              <InlineAlert tone="danger" title="Não foi possível salvar">
                {error.detail}
              </InlineAlert>
            </div>
          ) : null}
          <div className="sm:col-span-2">
            <Field id="event-title" label="Título" {...err("title")}>
              {(control) => (
                <Input
                  {...control}
                  name="title"
                  defaultValue={initial?.title ?? ""}
                  maxLength={150}
                />
              )}
            </Field>
          </div>
          <Field id="event-unit" label="Unidade" {...err("unit_id")}>
            {(control) => (
              <Select {...control} name="unit_id" defaultValue={initial?.unit_id ?? defaultUnitId}>
                {units.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.name}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field id="event-kind" label="Tipo" {...err("kind")}>
            {(control) => (
              <Select {...control} name="kind" defaultValue={initial?.kind ?? "holiday"}>
                {EVENT_KINDS.map((k) => (
                  <option key={k.value} value={k.value}>
                    {k.label}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field id="event-start" label="Primeiro dia" {...err("start_date")}>
            {(control) => (
              <Input
                {...control}
                name="start_date"
                type="date"
                defaultValue={initial?.start_date ?? ""}
              />
            )}
          </Field>
          <Field
            id="event-end"
            label="Último dia"
            hint="Vazio = mesmo dia"
            optional
            {...err("end_date")}
          >
            {(control) => (
              <Input
                {...control}
                name="end_date"
                type="date"
                defaultValue={initial?.end_date ?? ""}
              />
            )}
          </Field>
          <div className="sm:col-span-2">
            <Field id="event-description" label="Descrição" optional {...err("description")}>
              {(control) => (
                <Input
                  {...control}
                  name="description"
                  defaultValue={initial?.description ?? ""}
                  maxLength={2000}
                />
              )}
            </Field>
          </div>
          <label className="flex items-center gap-2 text-sm sm:col-span-2">
            <input
              type="checkbox"
              name="is_public"
              defaultChecked={initial?.is_public ?? true}
              className="size-4"
            />
            Visível para alunos, responsáveis e professores
          </label>
          <div className="flex justify-end gap-2 sm:col-span-2">
            <Button variant="secondary" onClick={onClose}>
              Cancelar
            </Button>
            <Button type="submit" loading={pending}>
              Salvar evento
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export interface CalendarEventsProps {
  events: readonly CalendarEvent[];
  units: readonly UnitOption[];
  canManage: boolean;
  defaultUnitId: string;
}

/** Eventos do calendário acadêmico (RF-NUC-004, HU-NUC-003). */
export function CalendarEvents({ events, units, canManage, defaultUnitId }: CalendarEventsProps) {
  const [editing, setEditing] = useState<CalendarEvent | "new" | null>(null);
  const [removing, setRemoving] = useState<CalendarEvent | null>(null);
  const removal = useAction();
  const unitName = new Map(units.map((u) => [u.id, u.name]));

  async function remove() {
    if (!removing) return;
    const result = await removal.run(() => bff("DELETE", `institution/events/${removing.id}`));
    if (result.ok) setRemoving(null);
  }

  return (
    <div className="flex flex-col gap-3">
      {canManage ? (
        <div className="flex justify-end">
          <Button onClick={() => setEditing("new")} disabled={units.length === 0}>
            <Plus aria-hidden="true" />
            Novo evento
          </Button>
        </div>
      ) : null}
      {removal.error ? (
        <InlineAlert tone="danger" title="Não foi possível remover">
          {removal.error.detail}
        </InlineAlert>
      ) : null}
      {events.length === 0 ? (
        <p className="text-text-muted text-sm">Nenhum evento no intervalo.</p>
      ) : (
        <Table caption="Eventos do calendário">
          <THead>
            <tr>
              <Th>Data</Th>
              <Th>Evento</Th>
              <Th>Tipo</Th>
              <Th>Unidade</Th>
              <Th>Efeito</Th>
              {canManage ? <Th className="text-right">Ações</Th> : null}
            </tr>
          </THead>
          <TBody>
            {events.map((e) => {
              const effect = effectLabel(e);
              return (
                <tr key={e.id}>
                  <Td className="whitespace-nowrap">
                    {e.start_date === e.end_date
                      ? formatDate(e.start_date)
                      : `${formatDate(e.start_date)} a ${formatDate(e.end_date)}`}
                  </Td>
                  <Td>
                    {e.title}
                    {!e.is_public ? (
                      <span className="text-text-muted block text-xs">Uso interno</span>
                    ) : null}
                  </Td>
                  <Td>{eventKindLabel(e.kind)}</Td>
                  <Td>{unitName.get(e.unit_id) ?? "—"}</Td>
                  <Td>
                    {effect ? <StatusBadge tone={effect.tone}>{effect.label}</StatusBadge> : "—"}
                  </Td>
                  {canManage ? (
                    <Td className="text-right">
                      <div className="flex justify-end gap-1">
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => setEditing(e)}
                          aria-label={`Editar ${e.title}`}
                        >
                          <Pencil aria-hidden="true" />
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => setRemoving(e)}
                          aria-label={`Remover ${e.title}`}
                        >
                          <Trash2 aria-hidden="true" />
                        </Button>
                      </div>
                    </Td>
                  ) : null}
                </tr>
              );
            })}
          </TBody>
        </Table>
      )}
      {editing ? (
        <EventDialog
          units={units}
          initial={editing === "new" ? null : editing}
          defaultUnitId={defaultUnitId}
          onClose={() => setEditing(null)}
        />
      ) : null}
      <ConfirmDialog
        open={removing !== null}
        onOpenChange={(value) => (value ? undefined : setRemoving(null))}
        title={`Remover ${removing?.title ?? "evento"}?`}
        consequence="O evento sai do calendário e o cômputo de dias letivos é recalculado. A remoção fica registrada na auditoria."
        confirmLabel="Remover evento"
        destructive
        loading={removal.pending}
        onConfirm={remove}
      />
    </div>
  );
}
