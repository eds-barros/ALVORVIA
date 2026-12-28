"use client";

import { FilePlus2, Plus, Send, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { Fragment, useState, type FormEvent } from "react";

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
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { formatDate } from "@/lib/format";
import { WEEKDAYS } from "@/lib/institution";
import {
  conflictText,
  plural,
  TIMETABLES,
  weekdayLabel,
  weeklyCount,
  type TimetableClassDetail,
  type TimetableDetail,
} from "@/lib/timetable";
import { cn } from "@/lib/utils";

const SPLIT_MAX = 4;

type Slot = TimetableDetail["bell_schedule"]["slots"][number];
type Entry = TimetableDetail["entries"][number];

interface Choice {
  section: string;
  room: string;
}

/** Aulas de um dia e horário: uma disciplina ou, com a turma dividida, até quatro. */
function CellDialog({
  timetable,
  detail,
  weekday,
  slot,
  onClose,
}: {
  timetable: TimetableDetail;
  detail: TimetableClassDetail;
  weekday: number;
  slot: Slot;
  onClose: () => void;
}) {
  const { run, pending, error } = useAction();
  const current = timetable.entries.filter((e) => e.weekday === weekday && e.slot_id === slot.id);
  const [choices, setChoices] = useState<Choice[]>(() =>
    current.length > 0
      ? current.map((e) => ({ section: e.section_id, room: e.room_id ?? "" }))
      : [{ section: "", room: "" }],
  );
  const change = (index: number, value: Partial<Choice>) =>
    setChoices((all) => all.map((c, i) => (i === index ? { ...c, ...value } : c)));

  async function save(chosen: Choice[]) {
    const result = await run(() =>
      bff("PUT", `scheduling/timetables/${timetable.id}/cells`, {
        weekday,
        slot_id: slot.id,
        lessons: chosen
          .filter((c) => c.section)
          .map((c) => ({ section_id: c.section, room_id: c.room || null })),
      }),
    );
    if (result.ok) onClose();
  }

  return (
    <Dialog open onOpenChange={(open) => (open ? undefined : onClose())}>
      <DialogContent className="max-h-[90dvh] overflow-y-auto">
        <DialogTitle>{weekdayLabel(weekday)}</DialogTitle>
        <DialogDescription>
          Das {slot.start_time} às {slot.end_time}. O professor é o que está alocado na disciplina.
        </DialogDescription>
        <form
          onSubmit={(event) => {
            event.preventDefault();
            void save(choices);
          }}
          className="flex flex-col gap-4"
        >
          {choices.map((c, i) => {
            const section = detail.sections.find((s) => s.id === c.section);
            const part = choices.length > 1 ? ` (parte ${i + 1})` : "";
            return (
              <div key={i} className="grid gap-3 sm:grid-cols-2">
                <Field
                  id={`cell-section-${i}`}
                  label={`Disciplina${part}`}
                  {...(section
                    ? { hint: section.teacher_names.join(", ") || "Sem professor alocado" }
                    : {})}
                >
                  {(control) => (
                    <Select
                      {...control}
                      value={c.section}
                      onChange={(e) => change(i, { section: e.target.value })}
                    >
                      <option value="">Sem aula</option>
                      {detail.sections.map((s) => (
                        <option key={s.id} value={s.id}>
                          {s.subject_name}
                        </option>
                      ))}
                    </Select>
                  )}
                </Field>
                <Field id={`cell-room-${i}`} label={`Sala${part}`}>
                  {(control) => (
                    <Select
                      {...control}
                      value={c.room}
                      onChange={(e) => change(i, { room: e.target.value })}
                    >
                      <option value="">
                        {detail.sections[0]?.default_room_name
                          ? `${detail.sections[0].default_room_name} (da turma)`
                          : "Não informar"}
                      </option>
                      {detail.rooms.map((r) => (
                        <option key={r.id} value={r.id}>
                          {r.name}
                        </option>
                      ))}
                    </Select>
                  )}
                </Field>
              </div>
            );
          })}
          {choices.length < SPLIT_MAX && choices.every((c) => c.section) ? (
            <Button
              variant="ghost"
              size="sm"
              className="self-start"
              onClick={() => setChoices((all) => [...all, { section: "", room: "" }])}
            >
              <Plus aria-hidden="true" />
              Dividir a turma neste horário
            </Button>
          ) : null}
          {error ? (
            <InlineAlert tone="danger" title="Não foi possível salvar">
              {error.fieldErrors.lessons?.[0] ?? error.detail}
            </InlineAlert>
          ) : null}
          <div className="flex flex-wrap justify-end gap-2">
            {current.length > 0 ? (
              <Button variant="ghost" disabled={pending} onClick={() => void save([])}>
                <Trash2 aria-hidden="true" />
                Deixar sem aula
              </Button>
            ) : null}
            <Button variant="secondary" onClick={onClose}>
              Cancelar
            </Button>
            <Button type="submit" loading={pending}>
              Salvar aula
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

/** Abre um rascunho; com os mesmos horários do quadro publicado, ele já vem preenchido. */
export function NewTimetableButton({ detail }: { detail: TimetableClassDetail }) {
  const router = useRouter();
  const { run, pending, error } = useAction();
  const [open, setOpen] = useState(false);
  const published = detail.versions.some((v) => v.status === "published");

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const result = await run(() =>
      bff<TimetableDetail>("POST", "scheduling/timetables", {
        owner_id: detail.id,
        bell_schedule_id: data.get("bell_schedule_id"),
        valid_from: String(data.get("valid_from") ?? "") || null,
      }),
    );
    if (result.ok) {
      setOpen(false);
      router.push(`${TIMETABLES}/${detail.id}?versao=${result.data.id}`);
    }
  }

  return (
    <>
      <Button onClick={() => setOpen(true)}>
        <FilePlus2 aria-hidden="true" />
        {published ? "Nova versão" : "Montar quadro"}
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogTitle>{published ? "Nova versão do quadro" : "Montar quadro"}</DialogTitle>
          <DialogDescription>
            {published
              ? "O quadro publicado continua valendo até a nova versão começar. Com os mesmos horários de aula, ela já vem com as aulas atuais."
              : "O quadro começa como rascunho: professores, alunos e famílias só veem depois de publicado."}
          </DialogDescription>
          <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
            <Field id="new-bell" label="Horários de aula">
              {(control) => (
                <Select {...control} name="bell_schedule_id">
                  {detail.bell_schedules.map((b) => (
                    <option key={b.id} value={b.id}>
                      {b.name}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
            <Field
              id="new-start"
              label="Começa a valer em"
              optional
              hint="Sem data, vale hoje ou o primeiro dia do período. Pode mudar antes de publicar."
              {...optionalError(error?.fieldErrors.valid_from)}
            >
              {(control) => (
                <Input
                  {...control}
                  name="valid_from"
                  type="date"
                  min={detail.period_start}
                  max={detail.period_end}
                />
              )}
            </Field>
            {error && !error.fieldErrors.valid_from ? (
              <InlineAlert tone="danger" title="Não foi possível abrir o rascunho">
                {error.detail}
              </InlineAlert>
            ) : null}
            <div className="flex justify-end gap-2">
              <Button variant="secondary" onClick={() => setOpen(false)}>
                Cancelar
              </Button>
              <Button type="submit" loading={pending}>
                Abrir rascunho
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </>
  );
}

function DraftBar({
  timetable,
  detail,
}: {
  timetable: TimetableDetail;
  detail: TimetableClassDetail;
}) {
  const router = useRouter();
  const { run, pending, error } = useAction();
  const [confirm, setConfirm] = useState<"publish" | "discard" | null>(null);
  const [start, setStart] = useState(timetable.valid_from);
  const replaces = detail.versions.some((v) => v.status === "published");
  const base = `scheduling/timetables/${timetable.id}`;
  const blocked = timetable.conflicts.length > 0 || timetable.entries.length === 0;

  return (
    <div className="border-border bg-surface flex flex-col gap-3 rounded-md border p-4">
      <div className="flex flex-wrap items-end gap-3">
        <Field
          id="draft-start"
          label="Começa a valer em"
          className="w-full sm:w-52"
          {...optionalError(error?.fieldErrors.valid_from)}
        >
          {(control) => (
            <Input
              {...control}
              type="date"
              value={start}
              min={detail.period_start}
              max={detail.period_end}
              onChange={(e) => setStart(e.target.value)}
            />
          )}
        </Field>
        {start && start !== timetable.valid_from ? (
          <Button
            variant="secondary"
            loading={pending}
            onClick={() => void run(() => bff("PATCH", base, { valid_from: start }))}
          >
            Salvar data
          </Button>
        ) : null}
        <div className="flex flex-wrap gap-2 sm:ml-auto">
          <Button variant="ghost" onClick={() => setConfirm("discard")}>
            <Trash2 aria-hidden="true" />
            Descartar rascunho
          </Button>
          <Button
            disabled={blocked || start !== timetable.valid_from}
            onClick={() => setConfirm("publish")}
          >
            <Send aria-hidden="true" />
            Publicar
          </Button>
        </div>
      </div>
      {error && !error.fieldErrors.valid_from ? (
        <InlineAlert tone="danger" title="Não foi possível concluir">
          {error.detail}
        </InlineAlert>
      ) : null}
      <ConfirmDialog
        open={confirm === "publish"}
        onOpenChange={(open) => (open ? undefined : setConfirm(null))}
        title="Publicar o quadro?"
        consequence={`Professores, alunos e famílias da turma passam a ver o horário, que vale a partir de ${formatDate(timetable.valid_from)}.${replaces ? " O quadro anterior deixa de valer nessa data." : ""} Depois de publicado, ele só muda com uma nova versão.`}
        confirmLabel="Publicar"
        loading={pending}
        onConfirm={async () => {
          await run(() => bff("POST", `${base}/publish`));
          setConfirm(null);
        }}
      />
      <ConfirmDialog
        open={confirm === "discard"}
        onOpenChange={(open) => (open ? undefined : setConfirm(null))}
        title="Descartar o rascunho?"
        consequence="As aulas deste rascunho são apagadas e não podem ser recuperadas. O quadro publicado não muda."
        confirmLabel="Descartar"
        destructive
        loading={pending}
        onConfirm={async () => {
          const result = await run(() => bff("DELETE", base), { refresh: false });
          setConfirm(null);
          if (result.ok) {
            router.push(`${TIMETABLES}/${detail.id}`);
            router.refresh();
          }
        }}
      />
    </div>
  );
}

/** Quadro semanal da turma: monta o rascunho ou mostra uma versão publicada. */
export function TimetableEditor({
  timetable,
  detail,
}: {
  timetable: TimetableDetail;
  detail: TimetableClassDetail;
}) {
  const [cell, setCell] = useState<{ weekday: number; slot: Slot } | null>(null);
  const editable = detail.can_manage && timetable.status === "draft";
  const { slots, has_saturday } = timetable.bell_schedule;
  const days = WEEKDAYS.slice(0, has_saturday ? 6 : 5);
  const sections = new Map(detail.sections.map((s) => [s.id, s]));
  const rooms = new Map(detail.rooms.map((r) => [r.id, r.name]));
  const inConflict = new Set(timetable.conflicts.flatMap((c) => c.entry_ids));
  const at = (weekday: number, slot: Slot) =>
    timetable.entries.filter((e) => e.weekday === weekday && e.slot_id === slot.id);

  const lesson = (e: Entry) => {
    const section = sections.get(e.section_id);
    return (
      <span key={e.id} className="flex flex-col items-start gap-0.5">
        <span className="font-medium">{section?.subject_name}</span>
        <span className="text-text-muted text-xs">
          {section?.teacher_names.join(", ") || "Sem professor"}
        </span>
        {e.room_id && rooms.has(e.room_id) ? (
          <span className="text-text-muted text-xs">{rooms.get(e.room_id)}</span>
        ) : null}
        {inConflict.has(e.id) ? <StatusBadge tone="danger">Conflito</StatusBadge> : null}
      </span>
    );
  };

  return (
    <div className="flex flex-col gap-4">
      {editable ? (
        <DraftBar key={timetable.valid_from} timetable={timetable} detail={detail} />
      ) : null}
      {timetable.conflicts.length > 0 ? (
        <InlineAlert
          tone="danger"
          title={plural(timetable.conflicts.length, "conflito a resolver", "conflitos a resolver")}
        >
          <ul className="list-disc pl-4">
            {timetable.conflicts.map((c, i) => (
              <li key={i}>{conflictText(c)}</li>
            ))}
          </ul>
        </InlineAlert>
      ) : null}
      <Table caption={`Quadro de horários de ${detail.name}`}>
        <THead>
          <tr>
            <Th>Horário</Th>
            {days.map((d) => (
              <Th key={d.value} className="min-w-36">
                {d.label}
              </Th>
            ))}
          </tr>
        </THead>
        <TBody>
          {slots.map((slot, i) => {
            const previous = slots[i - 1];
            return (
              <Fragment key={slot.id}>
                {previous && previous.end_time < slot.start_time ? (
                  <tr>
                    <td
                      colSpan={days.length + 1}
                      className="text-text-muted px-4 py-1 text-xs tabular-nums"
                    >
                      Intervalo, das {previous.end_time} às {slot.start_time}
                    </td>
                  </tr>
                ) : null}
                <tr>
                  <Td className="pt-4 align-top whitespace-nowrap tabular-nums">
                    {slot.start_time} às {slot.end_time}
                  </Td>
                  {days.map((d) => {
                    const entries = at(d.value, slot);
                    const content = (
                      <span className="flex flex-col gap-2">{entries.map(lesson)}</span>
                    );
                    return (
                      <Td key={d.value} className="p-1 align-top">
                        {editable ? (
                          <button
                            type="button"
                            onClick={() => setCell({ weekday: d.value, slot })}
                            aria-label={`${d.label}, ${slot.start_time}: ${entries.map((e) => sections.get(e.section_id)?.subject_name).join(" e ") || "sem aula"}. Alterar`}
                            className={cn(
                              "state-layer flex min-h-16 w-full items-start rounded-md p-3 text-left",
                              entries.length === 0 &&
                                "border-border text-text-muted items-center justify-center border border-dashed",
                            )}
                          >
                            {entries.length > 0 ? (
                              content
                            ) : (
                              <Plus className="size-4" aria-hidden="true" />
                            )}
                          </button>
                        ) : (
                          <div className="min-h-16 p-3">
                            {entries.length > 0 ? (
                              content
                            ) : (
                              <span className="text-text-muted text-xs">Sem aula</span>
                            )}
                          </div>
                        )}
                      </Td>
                    );
                  })}
                </tr>
              </Fragment>
            );
          })}
        </TBody>
      </Table>
      <section aria-labelledby="weekly-title" className="flex flex-col gap-2">
        <h2 id="weekly-title" className="text-lg font-semibold">
          Aulas por semana
        </h2>
        <ul className="grid gap-2 text-sm sm:grid-cols-2 xl:grid-cols-3">
          {weeklyCount(detail.sections, timetable.entries).map((s) => (
            <li
              key={s.id}
              className="border-border bg-surface flex items-start justify-between gap-3 rounded-md border px-4 py-3"
            >
              <span>
                <span className="block font-medium">{s.name}</span>
                <span className="text-text-muted block text-xs">
                  {s.teachers || "Sem professor alocado"}
                </span>
              </span>
              <span className="text-base font-semibold tabular-nums">{s.total}</span>
            </li>
          ))}
        </ul>
      </section>
      {cell ? (
        <CellDialog
          timetable={timetable}
          detail={detail}
          weekday={cell.weekday}
          slot={cell.slot}
          onClose={() => setCell(null)}
        />
      ) : null}
    </div>
  );
}
