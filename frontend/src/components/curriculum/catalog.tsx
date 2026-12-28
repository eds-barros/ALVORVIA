"use client";

import { Pencil, Plus, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, type FormEvent, type ReactNode } from "react";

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
import type { components } from "@/lib/api/schema";
import { bff, type BffError } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { DEGREE_TYPES, MODALITIES, parseList, ROOM_KINDS, STAGES } from "@/lib/curriculum";
import { EDUCATION_LEVELS } from "@/lib/institution";

type Program = components["schemas"]["Program"];
type Subject = components["schemas"]["Subject"];
type Room = components["schemas"]["Room"];
type UnitOption = components["schemas"]["UnitOption"];

export function FormError({ error, title }: { error: BffError | null; title: string }) {
  if (!error || Object.keys(error.fieldErrors).length > 0) return null;
  return (
    <InlineAlert tone="danger" title={title}>
      {error.detail}
    </InlineAlert>
  );
}

export const TEXTAREA =
  "border-outline bg-transparent text-text focus-visible:ring-focus rounded-lg border px-4 py-2.5 text-sm focus-visible:ring-2 focus-visible:outline-none";

interface FormDialogProps {
  trigger: (open: () => void) => ReactNode;
  title: string;
  description: string;
  submitLabel: string;
  errorTitle: string;
  onSubmit: (data: FormData) => Promise<boolean>;
  children: (err: (name: string) => { error?: string }) => ReactNode;
  error: BffError | null;
  pending: boolean;
  reset: () => void;
}

/** Diálogo com formulário em duas colunas, usado pelos cadastros desta tela. */
export function FormDialog(props: FormDialogProps) {
  const [open, setOpen] = useState(false);
  const err = (name: string) => optionalError(props.error?.fieldErrors[name]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (await props.onSubmit(new FormData(event.currentTarget))) setOpen(false);
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(value) => {
        setOpen(value);
        props.reset();
      }}
    >
      {props.trigger(() => setOpen(true))}
      <DialogContent>
        <DialogTitle>{props.title}</DialogTitle>
        <DialogDescription>{props.description}</DialogDescription>
        <form onSubmit={submit} noValidate className="grid gap-4 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <FormError error={props.error} title={props.errorTitle} />
          </div>
          {props.children(err)}
          <div className="flex justify-end gap-2 sm:col-span-2">
            <Button variant="secondary" onClick={() => setOpen(false)}>
              Cancelar
            </Button>
            <Button type="submit" loading={props.pending}>
              {props.submitLabel}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function EditButton({ label, onClick }: { label: string; onClick: () => void }) {
  return (
    <Button variant="secondary" onClick={onClick}>
      <Pencil aria-hidden="true" />
      {label}
    </Button>
  );
}

// ------------------------------------------------------------------ cursos

export function programBody(data: FormData): Record<string, unknown> {
  const level = String(data.get("education_level") ?? "basic");
  return {
    code: String(data.get("code") ?? "").trim(),
    name: String(data.get("name") ?? "").trim(),
    education_level: level,
    stage: level === "basic" ? String(data.get("stage") ?? "") : "",
    degree_type: level === "higher" ? String(data.get("degree_type") ?? "") : "",
    modality: String(data.get("modality") ?? "in_person"),
    emec_course_code: String(data.get("emec_course_code") ?? "").trim(),
    is_active: data.get("is_active") !== null,
  };
}

/** Cadastro e edição de curso (HU-CAD-007). O nível não muda depois de haver matriz. */
export function ProgramFormDialog({ initial }: { initial?: Program }) {
  const router = useRouter();
  const { run, pending, error, setError } = useAction();
  const [level, setLevel] = useState<string>(initial?.education_level ?? "basic");
  const locked = (initial?.curricula_count ?? 0) > 0;

  async function onSubmit(data: FormData) {
    const body = programBody(data);
    if (locked && initial) body.education_level = initial.education_level;
    const result = await run<Program>(() =>
      initial
        ? bff("PUT", `curriculum/programs/${initial.id}`, body)
        : bff("POST", "curriculum/programs", body),
    );
    if (result.ok && !initial) router.push(`/app/cursos/${result.data.id}`);
    return result.ok;
  }

  return (
    <FormDialog
      trigger={(open) =>
        initial ? (
          <EditButton label="Editar curso" onClick={open} />
        ) : (
          <Button onClick={open}>
            <Plus aria-hidden="true" />
            Novo curso
          </Button>
        )
      }
      title={initial ? "Editar curso" : "Novo curso"}
      description="Na educação básica, o curso é a etapa (ex.: Ensino Fundamental — Anos Iniciais). No superior, é o curso de graduação ou pós."
      submitLabel={initial ? "Salvar" : "Cadastrar curso"}
      errorTitle="Não foi possível salvar o curso"
      onSubmit={onSubmit}
      error={error}
      pending={pending}
      reset={() => setError(null)}
    >
      {(err) => (
        <>
          <Field id="program-code" label="Código" hint="Ex.: EF1, ADM" {...err("code")}>
            {(control) => (
              <Input {...control} name="code" defaultValue={initial?.code ?? ""} maxLength={20} />
            )}
          </Field>
          <Field id="program-name" label="Nome" {...err("name")}>
            {(control) => (
              <Input {...control} name="name" defaultValue={initial?.name ?? ""} maxLength={150} />
            )}
          </Field>
          <Field
            id="program-level"
            label="Nível de ensino"
            hint={locked ? "O curso já tem matriz; o nível não muda." : undefined}
            {...err("education_level")}
          >
            {(control) => (
              <Select
                {...control}
                name="education_level"
                value={level}
                disabled={locked}
                onChange={(event) => setLevel(event.target.value)}
              >
                {EDUCATION_LEVELS.map((l) => (
                  <option key={l.value} value={l.value}>
                    {l.label}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          {level === "basic" ? (
            <Field id="program-stage" label="Etapa" {...err("stage")}>
              {(control) => (
                <Select {...control} name="stage" defaultValue={initial?.stage || STAGES[1].value}>
                  {STAGES.map((s) => (
                    <option key={s.value} value={s.value}>
                      {s.label}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
          ) : (
            <Field id="program-degree" label="Grau" {...err("degree_type")}>
              {(control) => (
                <Select
                  {...control}
                  name="degree_type"
                  defaultValue={initial?.degree_type || DEGREE_TYPES[0].value}
                >
                  {DEGREE_TYPES.map((d) => (
                    <option key={d.value} value={d.value}>
                      {d.label}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
          )}
          <Field id="program-modality" label="Modalidade" {...err("modality")}>
            {(control) => (
              <Select {...control} name="modality" defaultValue={initial?.modality ?? "in_person"}>
                {MODALITIES.map((m) => (
                  <option key={m.value} value={m.value}>
                    {m.label}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          {level === "higher" ? (
            <Field id="program-emec" label="Código e-MEC" optional {...err("emec_course_code")}>
              {(control) => (
                <Input
                  {...control}
                  name="emec_course_code"
                  defaultValue={initial?.emec_course_code ?? ""}
                  maxLength={20}
                />
              )}
            </Field>
          ) : null}
          <label className="flex items-center gap-2 text-sm sm:col-span-2">
            <input
              type="checkbox"
              name="is_active"
              defaultChecked={initial?.is_active ?? true}
              className="size-4"
            />
            Curso ofertado (ativo)
          </label>
        </>
      )}
    </FormDialog>
  );
}

/** Unidades que ofertam o curso. Só aparecem as unidades do mesmo nível de ensino. */
export function ProgramUnitsForm({
  program,
  units,
  canManage,
}: {
  program: Program;
  units: readonly UnitOption[];
  canManage: boolean;
}) {
  const { run, pending, error } = useAction();
  const [saved, setSaved] = useState(false);
  const eligible = units.filter((u) =>
    program.education_level === "basic" ? u.offers_basic : u.offers_higher,
  );

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSaved(false);
    const unit_ids = new FormData(event.currentTarget).getAll("unit_ids").map(String);
    const result = await run(() =>
      bff("PUT", `curriculum/programs/${program.id}/units`, { unit_ids }),
    );
    setSaved(result.ok);
  }

  if (eligible.length === 0) {
    return (
      <p className="text-text-muted text-sm">
        Nenhuma unidade cadastrada oferta este nível de ensino.
      </p>
    );
  }
  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-3">
      {error ? (
        <InlineAlert tone="danger" title="Não foi possível salvar as unidades">
          {error.fieldErrors.unit_ids ?? error.detail}
        </InlineAlert>
      ) : null}
      {saved ? (
        <InlineAlert tone="success" title="Unidades salvas">
          A oferta do curso foi atualizada.
        </InlineAlert>
      ) : null}
      <fieldset className="flex flex-col gap-2">
        <legend className="sr-only">Unidades que ofertam o curso</legend>
        {eligible.map((u) => (
          <label key={u.id} className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              name="unit_ids"
              value={u.id}
              defaultChecked={program.unit_ids.includes(u.id)}
              disabled={!canManage}
              className="size-4"
            />
            {u.name}
          </label>
        ))}
      </fieldset>
      {canManage ? (
        <div>
          <Button type="submit" variant="secondary" loading={pending}>
            Salvar unidades
          </Button>
        </div>
      ) : null}
    </form>
  );
}

/** Cria a primeira matriz (ou a próxima versão em branco) do curso. */
export function NewCurriculumDialog({ programId, level }: { programId: string; level: string }) {
  const router = useRouter();
  const { run, pending, error, setError } = useAction();

  async function onSubmit(data: FormData) {
    const body: Record<string, unknown> = {
      program_id: programId,
      code: String(data.get("code") ?? "").trim(),
      valid_from_year: Number(data.get("valid_from_year") ?? 0),
      lesson_duration_minutes: Number(data.get("lesson_duration_minutes") ?? 50),
    };
    const result = await run<{ id: string }>(() => bff("POST", "curriculum/curricula", body));
    if (result.ok) router.push(`/app/matrizes/${result.data.id}`);
    return result.ok;
  }

  return (
    <FormDialog
      trigger={(open) => (
        <Button onClick={open}>
          <Plus aria-hidden="true" />
          Nova matriz
        </Button>
      )}
      title="Nova matriz curricular"
      description={
        level === "basic"
          ? "A matriz nasce em rascunho. Cadastre as séries ou anos e as disciplinas de cada um antes de ativar."
          : "A matriz nasce em rascunho. Cadastre os períodos, as disciplinas com créditos e os requisitos antes de ativar."
      }
      submitLabel="Criar rascunho"
      errorTitle="Não foi possível criar a matriz"
      onSubmit={onSubmit}
      error={error}
      pending={pending}
      reset={() => setError(null)}
    >
      {(err) => (
        <>
          <Field id="curriculum-code" label="Código" hint="Ex.: EF1-2027" {...err("code")}>
            {(control) => <Input {...control} name="code" maxLength={30} />}
          </Field>
          <Field id="curriculum-year" label="Vigência a partir de" {...err("valid_from_year")}>
            {(control) => (
              <Input
                {...control}
                name="valid_from_year"
                type="number"
                min={2000}
                max={2100}
                defaultValue={new Date().getFullYear() + 1}
              />
            )}
          </Field>
          <Field
            id="curriculum-lesson"
            label="Duração da hora-aula (min)"
            {...err("lesson_duration_minutes")}
          >
            {(control) => (
              <Input
                {...control}
                name="lesson_duration_minutes"
                type="number"
                min={1}
                max={240}
                defaultValue={50}
              />
            )}
          </Field>
        </>
      )}
    </FormDialog>
  );
}

// ------------------------------------------------------------------ disciplinas

export function subjectBody(data: FormData): Record<string, unknown> {
  return {
    code: String(data.get("code") ?? "").trim(),
    name: String(data.get("name") ?? "").trim(),
    knowledge_area: String(data.get("knowledge_area") ?? "").trim(),
    syllabus: String(data.get("syllabus") ?? "").trim(),
    is_active: data.get("is_active") !== null,
  };
}

/** Cadastro e edição de disciplina do catálogo. */
export function SubjectFormDialog({ initial }: { initial?: Subject }) {
  const { run, pending, error, setError } = useAction();

  async function onSubmit(data: FormData) {
    const body = subjectBody(data);
    const result = await run(() =>
      initial
        ? bff("PUT", `curriculum/subjects/${initial.id}`, body)
        : bff("POST", "curriculum/subjects", body),
    );
    return result.ok;
  }

  return (
    <FormDialog
      trigger={(open) =>
        initial ? (
          <Button variant="ghost" size="sm" onClick={open} aria-label={`Editar ${initial.name}`}>
            <Pencil aria-hidden="true" />
          </Button>
        ) : (
          <Button onClick={open}>
            <Plus aria-hidden="true" />
            Nova disciplina
          </Button>
        )
      }
      title={initial ? "Editar disciplina" : "Nova disciplina"}
      description="O catálogo é compartilhado por todas as matrizes. Disciplina em uso não é excluída: desative-a."
      submitLabel={initial ? "Salvar" : "Cadastrar disciplina"}
      errorTitle="Não foi possível salvar a disciplina"
      onSubmit={onSubmit}
      error={error}
      pending={pending}
      reset={() => setError(null)}
    >
      {(err) => (
        <>
          <Field id="subject-code" label="Código" hint="Ex.: MAT, ADM101" {...err("code")}>
            {(control) => (
              <Input {...control} name="code" defaultValue={initial?.code ?? ""} maxLength={20} />
            )}
          </Field>
          <Field id="subject-name" label="Nome" {...err("name")}>
            {(control) => (
              <Input {...control} name="name" defaultValue={initial?.name ?? ""} maxLength={150} />
            )}
          </Field>
          <Field
            id="subject-area"
            label="Área do conhecimento"
            optional
            {...err("knowledge_area")}
            className="sm:col-span-2"
          >
            {(control) => (
              <Input
                {...control}
                name="knowledge_area"
                defaultValue={initial?.knowledge_area ?? ""}
                maxLength={80}
              />
            )}
          </Field>
          <Field
            id="subject-syllabus"
            label="Ementa"
            optional
            {...err("syllabus")}
            className="sm:col-span-2"
          >
            {(control) => (
              <textarea
                {...control}
                name="syllabus"
                rows={4}
                defaultValue={initial?.syllabus ?? ""}
                className={TEXTAREA}
              />
            )}
          </Field>
          <label className="flex items-center gap-2 text-sm sm:col-span-2">
            <input
              type="checkbox"
              name="is_active"
              defaultChecked={initial?.is_active ?? true}
              className="size-4"
            />
            Disponível para novas matrizes
          </label>
        </>
      )}
    </FormDialog>
  );
}

/** Exclusão com confirmação; usada para disciplinas e salas. */
export function DeleteButton({
  path,
  name,
  consequence,
}: {
  path: string;
  name: string;
  consequence: string;
}) {
  const [open, setOpen] = useState(false);
  const { run, pending, error, setError } = useAction();

  async function confirm() {
    const result = await run(() => bff("DELETE", path));
    if (result.ok) setOpen(false);
  }

  return (
    <>
      <Button
        variant="ghost"
        size="sm"
        onClick={() => setOpen(true)}
        aria-label={`Excluir ${name}`}
      >
        <Trash2 aria-hidden="true" />
      </Button>
      {open ? (
        <ConfirmDialog
          open
          onOpenChange={(value) => {
            setOpen(value);
            setError(null);
          }}
          title={`Excluir ${name}?`}
          consequence={error ? error.detail : consequence}
          confirmLabel="Excluir"
          destructive
          loading={pending}
          onConfirm={confirm}
        />
      ) : null}
    </>
  );
}

// ------------------------------------------------------------------ salas

export function roomBody(data: FormData): Record<string, unknown> {
  return {
    unit_id: String(data.get("unit_id") ?? ""),
    code: String(data.get("code") ?? "").trim(),
    name: String(data.get("name") ?? "").trim(),
    kind: String(data.get("kind") ?? "classroom"),
    capacity: Number(data.get("capacity") ?? 0),
    resources: parseList(String(data.get("resources") ?? "")),
    is_accessible: data.get("is_accessible") !== null,
    is_active: data.get("is_active") !== null,
  };
}

/** Cadastro e edição de sala, laboratório ou espaço (RF-CAD-015). A unidade não muda depois. */
export function RoomFormDialog({
  units,
  initial,
}: {
  units: readonly UnitOption[];
  initial?: Room;
}) {
  const { run, pending, error, setError } = useAction();

  async function onSubmit(data: FormData) {
    const body = roomBody(data);
    if (initial) body.unit_id = initial.unit_id;
    const result = await run(() =>
      initial
        ? bff("PUT", `curriculum/rooms/${initial.id}`, body)
        : bff("POST", "curriculum/rooms", body),
    );
    return result.ok;
  }

  return (
    <FormDialog
      trigger={(open) =>
        initial ? (
          <Button variant="ghost" size="sm" onClick={open} aria-label={`Editar ${initial.name}`}>
            <Pencil aria-hidden="true" />
          </Button>
        ) : (
          <Button onClick={open} disabled={units.length === 0}>
            <Plus aria-hidden="true" />
            Nova sala
          </Button>
        )
      }
      title={initial ? "Editar sala" : "Nova sala"}
      description="A capacidade da sala orienta a capacidade das turmas que a usam."
      submitLabel={initial ? "Salvar" : "Cadastrar sala"}
      errorTitle="Não foi possível salvar a sala"
      onSubmit={onSubmit}
      error={error}
      pending={pending}
      reset={() => setError(null)}
    >
      {(err) => (
        <>
          {initial ? null : (
            <Field id="room-unit" label="Unidade" {...err("unit_id")} className="sm:col-span-2">
              {(control) => (
                <Select {...control} name="unit_id" defaultValue={units[0]?.id}>
                  {units.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.name}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
          )}
          <Field id="room-code" label="Código" hint="Ex.: 101, LAB-2" {...err("code")}>
            {(control) => (
              <Input {...control} name="code" defaultValue={initial?.code ?? ""} maxLength={20} />
            )}
          </Field>
          <Field id="room-name" label="Nome" {...err("name")}>
            {(control) => (
              <Input {...control} name="name" defaultValue={initial?.name ?? ""} maxLength={80} />
            )}
          </Field>
          <Field id="room-kind" label="Tipo" {...err("kind")}>
            {(control) => (
              <Select {...control} name="kind" defaultValue={initial?.kind ?? "classroom"}>
                {ROOM_KINDS.map((k) => (
                  <option key={k.value} value={k.value}>
                    {k.label}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field id="room-capacity" label="Capacidade" {...err("capacity")}>
            {(control) => (
              <Input
                {...control}
                name="capacity"
                type="number"
                min={1}
                max={5000}
                defaultValue={initial?.capacity ?? 30}
              />
            )}
          </Field>
          <Field
            id="room-resources"
            label="Recursos"
            optional
            hint="Separe por vírgulas. Ex.: projetor, ar-condicionado"
            {...err("resources")}
            className="sm:col-span-2"
          >
            {(control) => (
              <Input
                {...control}
                name="resources"
                defaultValue={initial?.resources.join(", ") ?? ""}
                maxLength={800}
              />
            )}
          </Field>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              name="is_accessible"
              defaultChecked={initial?.is_accessible ?? false}
              className="size-4"
            />
            Acessível
          </label>
          <label className="flex items-center gap-2 text-sm">
            <input
              type="checkbox"
              name="is_active"
              defaultChecked={initial?.is_active ?? true}
              className="size-4"
            />
            Disponível para uso
          </label>
        </>
      )}
    </FormDialog>
  );
}
