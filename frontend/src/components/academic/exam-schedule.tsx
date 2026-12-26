"use client";

import { CalendarPlus, Pencil, Send, Trash2 } from "lucide-react";
import Link from "next/link";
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
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { examBatch, weekdayName, type Exam, type ExamClassOption } from "@/lib/exams";
import { formatDate } from "@/lib/format";

const SCROLL = "max-h-[90dvh] overflow-y-auto";
const NAME_MAX = 60;
const CONTENT_MAX = 2000;

function PublishField({ defaultChecked }: { defaultChecked: boolean }) {
  return (
    <label className="flex items-start gap-2 text-sm">
      <input
        type="checkbox"
        name="is_published"
        defaultChecked={defaultChecked}
        className="mt-0.5 size-4"
      />
      <span>
        Publicar no portal
        <span className="text-text-muted block">
          Alunos, responsáveis e professores passam a ver. Alunos e responsáveis são avisados agora
          e a cada mudança. Desmarcado, fica em rascunho.
        </span>
      </span>
    </label>
  );
}

/** Marca as provas de uma turma: um nome e uma data por disciplina. */
function BatchDialog({
  options,
  defaultClassId,
  onClose,
}: {
  options: readonly ExamClassOption[];
  defaultClassId: string;
  onClose: (saved?: Exam[]) => void;
}) {
  const { run, pending, error, setError } = useAction();
  const [invalid, setInvalid] = useState("");
  const [selected, setSelected] = useState(
    () => options.find((o) => o.id === defaultClassId) ?? options[0],
  );
  const severalUnits = new Set(options.map((o) => o.unit_id)).size > 1;
  const severalPeriods = new Set(options.map((o) => o.period_name)).size > 1;

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected) return;
    setError(null);
    const body = examBatch(new FormData(event.currentTarget), selected);
    if ("error" in body) {
      setInvalid(body.error);
      return;
    }
    setInvalid("");
    const result = await run(() => bff<Exam[]>("POST", "academic/exams", body));
    if (result.ok) onClose(result.data);
  }

  const message = invalid || error?.detail;
  return (
    <Dialog open onOpenChange={(value) => (value ? undefined : onClose())}>
      <DialogContent className={`${SCROLL} max-w-2xl`}>
        <DialogTitle>Marcar provas</DialogTitle>
        <DialogDescription>
          Preencha a data das disciplinas que terão prova. As que ficarem sem data não entram.
        </DialogDescription>
        <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field id="exam-class" label="Turma">
              {(control) => (
                <Select
                  {...control}
                  value={selected?.id ?? ""}
                  onChange={(e) => setSelected(options.find((o) => o.id === e.target.value))}
                >
                  {options.map((o) => (
                    <option key={o.id} value={o.id}>
                      {[o.name, severalPeriods && o.period_name, severalUnits && o.unit_name]
                        .filter(Boolean)
                        .join(", ")}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
            <Field id="exam-name" label="Nome da prova" {...optionalError(error?.fieldErrors.name)}>
              {(control) => (
                <Input
                  {...control}
                  name="name"
                  maxLength={NAME_MAX}
                  placeholder="Prova do 1º bimestre"
                />
              )}
            </Field>
          </div>
          <div key={selected?.id} className="divide-border border-border divide-y border-y">
            {selected?.sections.map((s) => (
              <fieldset key={s.id} className="py-3">
                <legend className="float-left mb-2 w-full text-sm font-bold">
                  {s.subject_name}
                </legend>
                <div className="clear-both grid gap-3 sm:grid-cols-[10rem_8rem_1fr]">
                  <Field id={`date-${s.id}`} label="Data">
                    {(control) => <Input {...control} name={control.id} type="date" />}
                  </Field>
                  <Field id={`time-${s.id}`} label="Início" optional>
                    {(control) => <Input {...control} name={control.id} type="time" />}
                  </Field>
                  <Field id={`content-${s.id}`} label="Matéria" optional>
                    {(control) => <Input {...control} name={control.id} maxLength={CONTENT_MAX} />}
                  </Field>
                </div>
              </fieldset>
            ))}
          </div>
          <PublishField defaultChecked />
          {message ? (
            <InlineAlert tone="danger" title="Não foi possível salvar">
              {message}
            </InlineAlert>
          ) : null}
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => onClose()}>
              Cancelar
            </Button>
            <Button type="submit" loading={pending}>
              Salvar provas
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function EditDialog({ exam, onClose }: { exam: Exam; onClose: () => void }) {
  const { run, pending, error } = useAction();

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const result = await run(() =>
      bff("PUT", `academic/exams/${exam.id}`, {
        name: String(data.get("name") ?? "").trim(),
        date: String(data.get("date") ?? ""),
        start_time: String(data.get("start_time") ?? "") || null,
        content: String(data.get("content") ?? "").trim(),
        is_published: data.get("is_published") === "on",
      }),
    );
    if (result.ok) onClose();
  }

  const err = (name: string) => optionalError(error?.fieldErrors[name]);
  return (
    <Dialog open onOpenChange={(value) => (value ? undefined : onClose())}>
      <DialogContent className={SCROLL}>
        <DialogTitle>Editar prova</DialogTitle>
        <DialogDescription>
          {[exam.subject_name, exam.class_group_name].filter(Boolean).join(", ")}
        </DialogDescription>
        <form onSubmit={onSubmit} noValidate className="grid gap-4 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <Field id="edit-name" label="Nome da prova" {...err("name")}>
              {(control) => (
                <Input {...control} name="name" defaultValue={exam.name} maxLength={NAME_MAX} />
              )}
            </Field>
          </div>
          <Field id="edit-date" label="Data" {...err("date")}>
            {(control) => <Input {...control} name="date" type="date" defaultValue={exam.date} />}
          </Field>
          <Field id="edit-time" label="Início" optional {...err("start_time")}>
            {(control) => (
              <Input
                {...control}
                name="start_time"
                type="time"
                defaultValue={exam.start_time ?? ""}
              />
            )}
          </Field>
          <div className="sm:col-span-2">
            <Field id="edit-content" label="Matéria" optional {...err("content")}>
              {(control) => (
                <Input
                  {...control}
                  name="content"
                  defaultValue={exam.content}
                  maxLength={CONTENT_MAX}
                />
              )}
            </Field>
          </div>
          <div className="sm:col-span-2">
            <PublishField defaultChecked={exam.is_published} />
          </div>
          {error && Object.keys(error.fieldErrors).length === 0 ? (
            <div className="sm:col-span-2">
              <InlineAlert tone="danger" title="Não foi possível salvar">
                {error.detail}
              </InlineAlert>
            </div>
          ) : null}
          <div className="flex justify-end gap-2 sm:col-span-2">
            <Button variant="secondary" onClick={onClose}>
              Cancelar
            </Button>
            <Button type="submit" loading={pending}>
              Salvar prova
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export interface ExamScheduleProps {
  exams: readonly Exam[];
  /** Turmas em que se pode marcar prova. Vazio para quem só consulta. */
  options: readonly ExamClassOption[];
  canManage: boolean;
  defaultClassId: string;
  /** Intervalo exibido, para avisar quando a prova marcada fica fora dele. */
  from: string;
  to: string;
}

/** Provas do intervalo: cadastro por turma, publicação e consulta (HU-ACA-007). */
export function ExamSchedule({
  exams,
  options,
  canManage,
  defaultClassId,
  from,
  to,
}: ExamScheduleProps) {
  const [adding, setAdding] = useState(false);
  const [saved, setSaved] = useState<Exam[]>([]);
  const [editing, setEditing] = useState<Exam | null>(null);
  const [removing, setRemoving] = useState<Exam | null>(null);
  const [publishing, setPublishing] = useState(false);
  const action = useAction();
  const outside = saved.find((e) => e.date < from || e.date > to);
  const drafts = exams.filter((e) => !e.is_published);

  async function remove() {
    if (!removing) return;
    await action.run(() => bff("DELETE", `academic/exams/${removing.id}`));
    setRemoving(null);
  }

  async function publish() {
    await action.run(() => bff("POST", "academic/exams/publish", { ids: drafts.map((e) => e.id) }));
    setPublishing(false);
  }

  return (
    <div className="flex flex-col gap-3">
      {canManage ? (
        <div className="flex flex-wrap justify-end gap-2">
          {drafts.length > 0 ? (
            <Button variant="secondary" onClick={() => setPublishing(true)}>
              <Send aria-hidden="true" />
              Publicar {drafts.length} em rascunho
            </Button>
          ) : null}
          <Button
            onClick={() => {
              setSaved([]);
              setAdding(true);
            }}
            disabled={options.length === 0}
          >
            <CalendarPlus aria-hidden="true" />
            Marcar provas
          </Button>
        </div>
      ) : null}
      {canManage && options.length === 0 ? (
        <p className="text-text-muted text-sm">
          Para marcar provas, cadastre uma turma com disciplinas em um período letivo aberto.
        </p>
      ) : null}
      {saved.length > 0 ? (
        <InlineAlert tone="success" title={`${saved.length} prova(s) marcada(s)`}>
          {outside ? (
            <>
              A data fica fora do intervalo exibido.{" "}
              <Link
                href={`/app/calendario?date_from=${outside.date.slice(0, 4)}-01-01&date_to=${outside.date.slice(0, 4)}-12-31`}
                className="text-link font-medium underline-offset-4 hover:underline"
              >
                Ver o calendário de {outside.date.slice(0, 4)}
              </Link>
            </>
          ) : null}
        </InlineAlert>
      ) : null}
      {action.error ? (
        <InlineAlert tone="danger" title="Não foi possível concluir">
          {action.error.detail}
        </InlineAlert>
      ) : null}
      {exams.length === 0 ? (
        <p className="text-text-muted text-sm">Nenhuma prova no intervalo.</p>
      ) : (
        <Table caption="Provas do calendário">
          <THead>
            <tr>
              <Th>Data</Th>
              <Th>Turma</Th>
              <Th>Disciplina</Th>
              <Th>Prova</Th>
              {canManage ? <Th>Situação</Th> : null}
              {canManage ? <Th className="text-right">Ações</Th> : null}
            </tr>
          </THead>
          <TBody>
            {exams.map((e) => {
              const target = `${e.name} de ${e.subject_name}, ${formatDate(e.date)}`;
              return (
                <tr key={e.id}>
                  <Td className="whitespace-nowrap">
                    {formatDate(e.date)}
                    <span className="text-text-muted block text-xs">
                      {weekdayName(e.date)}
                      {e.start_time ? `, ${e.start_time}` : ""}
                    </span>
                  </Td>
                  <Td>{e.class_group_name || "—"}</Td>
                  <Td>{e.subject_name}</Td>
                  <Td>
                    {e.name}
                    {e.content ? (
                      <span className="text-text-muted block text-xs whitespace-pre-line">
                        {e.content}
                      </span>
                    ) : null}
                  </Td>
                  {canManage ? (
                    <Td>
                      <StatusBadge tone={e.is_published ? "success" : "neutral"}>
                        {e.is_published ? "Publicada" : "Rascunho"}
                      </StatusBadge>
                    </Td>
                  ) : null}
                  {canManage ? (
                    <Td className="text-right">
                      <div className="flex justify-end gap-1">
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => setEditing(e)}
                          aria-label={`Editar ${target}`}
                        >
                          <Pencil aria-hidden="true" />
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => setRemoving(e)}
                          aria-label={`Remover ${target}`}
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
      {adding ? (
        <BatchDialog
          options={options}
          defaultClassId={defaultClassId}
          onClose={(created) => {
            setAdding(false);
            setSaved(created ?? []);
          }}
        />
      ) : null}
      {editing ? <EditDialog exam={editing} onClose={() => setEditing(null)} /> : null}
      <ConfirmDialog
        open={removing !== null}
        onOpenChange={(value) => (value ? undefined : setRemoving(null))}
        title={`Remover ${removing?.name ?? "prova"} de ${removing?.subject_name ?? ""}?`}
        consequence={
          removing?.is_published
            ? "A prova sai do calendário e do portal, e alunos e responsáveis são avisados. A remoção fica registrada na auditoria."
            : "A prova sai do calendário. A remoção fica registrada na auditoria."
        }
        confirmLabel="Remover prova"
        destructive
        loading={action.pending}
        onConfirm={remove}
      />
      <ConfirmDialog
        open={publishing}
        onOpenChange={setPublishing}
        title={`Publicar ${drafts.length} prova(s)?`}
        consequence="Alunos, responsáveis e professores das turmas passam a ver estas provas, e alunos e responsáveis são avisados. São as provas em rascunho da lista, conforme os filtros."
        confirmLabel="Publicar provas"
        loading={action.pending}
        onConfirm={publish}
      />
    </div>
  );
}
