"use client";

import { Copy, Pencil, Plus, Trash2, X } from "lucide-react";
import { useState, type FormEvent } from "react";

import { optionalError } from "@/components/access/invite-user-dialog";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  ConfirmDialog,
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { plural, type BellSchedule } from "@/lib/timetable";

const SLOTS_MAX = 20;

interface SlotRow {
  key: number;
  id: string | null;
  start: string;
  end: string;
}

interface Unit {
  id: string;
  name: string;
}

let nextKey = 0;
const row = (id: string | null, start = "", end = ""): SlotRow => ({
  key: nextKey++,
  id,
  start,
  end,
});

/** Cadastro e edição. Com `copy`, parte dos horários de outro conjunto e grava um novo. */
function BellDialog({
  item,
  copy = false,
  units,
  onClose,
}: {
  item?: BellSchedule;
  copy?: boolean;
  units: readonly Unit[];
  onClose: () => void;
}) {
  const { run, pending, error } = useAction();
  const editing = Boolean(item) && !copy;
  const locked = editing && Boolean(item?.is_locked);
  const [slots, setSlots] = useState<SlotRow[]>(() =>
    item ? item.slots.map((s) => row(copy ? null : s.id, s.start_time, s.end_time)) : [row(null)],
  );
  const change = (key: number, value: Partial<SlotRow>) =>
    setSlots((all) => all.map((s) => (s.key === key ? { ...s, ...value } : s)));

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const body = {
      name: String(data.get("name") ?? "").trim(),
      has_saturday: locked ? item!.has_saturday : data.get("has_saturday") === "on",
      slots: slots.map((s) => ({ id: s.id, start_time: s.start, end_time: s.end })),
    };
    const result = await run(() =>
      editing
        ? bff("PUT", `scheduling/bell-schedules/${item!.id}`, body)
        : bff("POST", "scheduling/bell-schedules", { ...body, unit_id: data.get("unit_id") }),
    );
    if (result.ok) onClose();
  }

  return (
    <Dialog open onOpenChange={(open) => (open ? undefined : onClose())}>
      <DialogContent className="max-h-[90dvh] overflow-y-auto">
        <DialogTitle>{editing ? "Editar horários" : "Novo conjunto de horários"}</DialogTitle>
        <DialogDescription>
          {locked
            ? "Já há quadro publicado com estes horários: só o nome pode mudar. Para outros horários, duplique o conjunto."
            : "Informe o início e o fim de cada aula. O intervalo é o tempo entre uma aula e outra."}
        </DialogDescription>
        <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
          <Field id="bell-name" label="Nome" {...optionalError(error?.fieldErrors.name)}>
            {(control) => (
              <Input
                {...control}
                name="name"
                maxLength={60}
                defaultValue={copy ? `${item?.name} (cópia)` : item?.name}
                placeholder="Manhã, Fundamental 2"
              />
            )}
          </Field>
          {editing ? null : (
            <Field id="bell-unit" label="Unidade" {...optionalError(error?.fieldErrors.unit_id)}>
              {(control) => (
                <Select {...control} name="unit_id" defaultValue={item?.unit_id ?? units[0]?.id}>
                  {units.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.name}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
          )}
          <fieldset disabled={locked} className="flex flex-col gap-2">
            <legend className="mb-2 text-sm font-medium">Aulas do dia</legend>
            {slots.map((s, i) => (
              <div key={s.key} className="flex items-center gap-2">
                <span className="w-7 shrink-0 text-sm tabular-nums">{i + 1}ª</span>
                <Input
                  type="time"
                  aria-label={`Início da ${i + 1}ª aula`}
                  value={s.start}
                  onChange={(e) => change(s.key, { start: e.target.value })}
                />
                <span className="text-sm">às</span>
                <Input
                  type="time"
                  aria-label={`Fim da ${i + 1}ª aula`}
                  value={s.end}
                  onChange={(e) => change(s.key, { end: e.target.value })}
                />
                {locked ? null : (
                  <Button
                    variant="ghost"
                    size="sm"
                    aria-label={`Retirar a ${i + 1}ª aula`}
                    disabled={slots.length === 1}
                    onClick={() => setSlots((all) => all.filter((x) => x.key !== s.key))}
                  >
                    <X aria-hidden="true" />
                  </Button>
                )}
              </div>
            ))}
            {locked || slots.length >= SLOTS_MAX ? null : (
              <Button
                variant="secondary"
                size="sm"
                className="self-start"
                onClick={() => setSlots((all) => [...all, row(null, all.at(-1)?.end ?? "")])}
              >
                <Plus aria-hidden="true" />
                Incluir aula
              </Button>
            )}
            <label className="mt-2 flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                name="has_saturday"
                defaultChecked={item?.has_saturday ?? false}
                className="size-4"
              />
              Tem aula aos sábados
            </label>
          </fieldset>
          {error ? (
            <InlineAlert tone="danger" title="Não foi possível salvar">
              {error.fieldErrors.slots ? "Confira o início e o fim de cada aula." : error.detail}
            </InlineAlert>
          ) : null}
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={onClose}>
              Cancelar
            </Button>
            <Button type="submit" loading={pending}>
              Salvar horários
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

/** Conjuntos de horários de aula de cada unidade. */
export function BellSchedules({
  items,
  units,
  canManage,
}: {
  items: readonly BellSchedule[];
  units: readonly Unit[];
  canManage: boolean;
}) {
  const [form, setForm] = useState<{ item?: BellSchedule; copy?: boolean } | null>(null);
  const [removing, setRemoving] = useState<BellSchedule | null>(null);
  const { run, pending, error } = useAction();
  return (
    <div className="flex flex-col gap-4">
      {canManage ? (
        <Button className="self-start" onClick={() => setForm({})}>
          <Plus aria-hidden="true" />
          Novo conjunto
        </Button>
      ) : null}
      {error ? (
        <InlineAlert tone="danger" title="Não foi possível excluir">
          {error.detail}
        </InlineAlert>
      ) : null}
      {items.length === 0 ? (
        <EmptyState
          title="Nenhum horário de aula cadastrado"
          description="Cadastre o início e o fim das aulas de cada turno antes de montar o quadro das turmas."
        />
      ) : (
        <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {items.map((b) => (
            <li key={b.id}>
              <Card className="h-full">
                <CardHeader>
                  <CardTitle>{b.name}</CardTitle>
                  <p className="text-text-muted text-sm">
                    {[
                      b.unit_name,
                      b.has_saturday ? "segunda a sábado" : "segunda a sexta",
                      plural(b.timetable_count, "quadro", "quadros"),
                    ].join(", ")}
                  </p>
                </CardHeader>
                <CardContent className="flex flex-col gap-3">
                  <ol className="text-sm tabular-nums">
                    {b.slots.map((s, i) => (
                      <li key={s.id}>
                        {i + 1}ª aula: {s.start_time} às {s.end_time}
                      </li>
                    ))}
                  </ol>
                  {canManage ? (
                    <div className="flex flex-wrap gap-1">
                      <Button
                        variant="ghost"
                        size="sm"
                        aria-label={`Editar ${b.name}`}
                        onClick={() => setForm({ item: b })}
                      >
                        <Pencil aria-hidden="true" />
                        Editar
                      </Button>
                      <Button
                        variant="ghost"
                        size="sm"
                        aria-label={`Duplicar ${b.name}`}
                        onClick={() => setForm({ item: b, copy: true })}
                      >
                        <Copy aria-hidden="true" />
                        Duplicar
                      </Button>
                      {b.timetable_count === 0 ? (
                        <Button
                          variant="ghost"
                          size="sm"
                          aria-label={`Excluir ${b.name}`}
                          onClick={() => setRemoving(b)}
                        >
                          <Trash2 aria-hidden="true" />
                          Excluir
                        </Button>
                      ) : null}
                    </div>
                  ) : null}
                </CardContent>
              </Card>
            </li>
          ))}
        </ul>
      )}
      {form ? <BellDialog {...form} units={units} onClose={() => setForm(null)} /> : null}
      <ConfirmDialog
        open={removing !== null}
        onOpenChange={(open) => (open ? undefined : setRemoving(null))}
        title={`Excluir ${removing?.name ?? ""}?`}
        consequence="O conjunto de horários é apagado. Nenhum quadro usa estes horários."
        confirmLabel="Excluir"
        loading={pending}
        onConfirm={async () => {
          await run(() => bff("DELETE", `scheduling/bell-schedules/${removing!.id}`));
          setRemoving(null);
        }}
      />
    </div>
  );
}
