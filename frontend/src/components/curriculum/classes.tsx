"use client";

import { Pencil, Plus, UserPlus } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { DeleteButton, FormDialog } from "@/components/curriculum/catalog";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import type { components } from "@/lib/api/schema";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { optionalDecimal, optionalNumber, SHIFTS, TEACHING_ROLES } from "@/lib/curriculum";

type ClassGroup = components["schemas"]["ClassGroup"];
type ClassGroupDetail = components["schemas"]["ClassGroupDetail"];
type Section = components["schemas"]["Section"];
type Assignment = components["schemas"]["TeachingAssignment"];
type OfferOptions = components["schemas"]["OfferOptions"];

function text(data: FormData, name: string): string {
  return String(data.get(name) ?? "").trim();
}

function nullable(data: FormData, name: string): string | null {
  return text(data, name) || null;
}

function ShiftField({ id, value, error }: { id: string; value?: string; error?: string }) {
  return (
    <Field id={id} label="Turno" error={error}>
      {(control) => (
        <Select {...control} name="shift" defaultValue={value ?? "morning"}>
          {SHIFTS.map((s) => (
            <option key={s.value} value={s.value}>
              {s.label}
            </option>
          ))}
        </Select>
      )}
    </Field>
  );
}

function RoomField({
  id,
  name,
  rooms,
  value,
  error,
}: {
  id: string;
  name: string;
  rooms: OfferOptions["rooms"];
  value?: string | null;
  error?: string;
}) {
  return (
    <Field id={id} label="Sala" optional error={error}>
      {(control) => (
        <Select {...control} name={name} defaultValue={value ?? ""}>
          <option value="">Sem sala definida</option>
          {rooms.map((r) => (
            <option key={r.id} value={r.id}>
              {r.name}
            </option>
          ))}
        </Select>
      )}
    </Field>
  );
}

// ------------------------------------------------------------------ turmas

export function classGroupBody(data: FormData): Record<string, unknown> {
  return {
    unit_id: text(data, "unit_id"),
    academic_period_id: text(data, "academic_period_id"),
    level_id: text(data, "level_id"),
    name: text(data, "name"),
    shift: text(data, "shift") || "morning",
    capacity: Number(data.get("capacity") ?? 0),
    default_room_id: nullable(data, "default_room_id"),
  };
}

/** Cadastro e edição de turma da educação básica (HU-CAD-007). Na criação, gera as turmas-disciplina. */
export function ClassGroupFormDialog({
  unitId,
  options,
  initial,
}: {
  unitId: string;
  options: OfferOptions;
  initial?: ClassGroup;
}) {
  const router = useRouter();
  const { run, pending, error, setError } = useAction();
  const periods = options.periods.filter((p) => p.education_level === "basic");
  const ready = periods.length > 0 && options.levels.length > 0;

  async function onSubmit(data: FormData) {
    const body = classGroupBody(data);
    const result = await run<ClassGroupDetail>(() =>
      initial
        ? bff("PUT", `curriculum/class-groups/${initial.id}`, {
            name: body.name,
            shift: body.shift,
            capacity: body.capacity,
            default_room_id: body.default_room_id,
          })
        : bff("POST", "curriculum/class-groups", { ...body, unit_id: unitId }),
    );
    if (result.ok && !initial) router.push(`/app/turmas/${result.data.id}`);
    return result.ok;
  }

  return (
    <FormDialog
      trigger={(open) =>
        initial ? (
          <Button variant="secondary" onClick={open}>
            <Pencil aria-hidden="true" />
            Editar turma
          </Button>
        ) : (
          <Button onClick={open} disabled={!ready}>
            <Plus aria-hidden="true" />
            Nova turma
          </Button>
        )
      }
      title={initial ? "Editar turma" : "Nova turma"}
      description={
        initial
          ? "O turno é repassado às turmas-disciplina."
          : "Uma turma-disciplina é gerada para cada disciplina da série na matriz vigente."
      }
      submitLabel={initial ? "Salvar" : "Criar turma"}
      errorTitle="Não foi possível salvar a turma"
      onSubmit={onSubmit}
      error={error}
      pending={pending}
      reset={() => setError(null)}
    >
      {(err) => (
        <>
          {initial ? null : (
            <>
              <Field id="group-period" label="Período letivo" {...err("academic_period_id")}>
                {(control) => (
                  <Select {...control} name="academic_period_id" defaultValue={periods[0]?.id}>
                    {periods.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name}
                      </option>
                    ))}
                  </Select>
                )}
              </Field>
              <Field id="group-level" label="Série ou ano" {...err("level_id")}>
                {(control) => (
                  <Select {...control} name="level_id" defaultValue={options.levels[0]?.id}>
                    {options.levels.map((l) => (
                      <option key={l.id} value={l.id}>
                        {l.name}
                      </option>
                    ))}
                  </Select>
                )}
              </Field>
            </>
          )}
          <Field id="group-name" label="Nome" hint="Ex.: 5º A" {...err("name")}>
            {(control) => (
              <Input {...control} name="name" defaultValue={initial?.name ?? ""} maxLength={40} />
            )}
          </Field>
          <ShiftField id="group-shift" value={initial?.shift} {...err("shift")} />
          <Field id="group-capacity" label="Vagas" {...err("capacity")}>
            {(control) => (
              <Input
                {...control}
                name="capacity"
                type="number"
                min={1}
                max={200}
                defaultValue={initial?.capacity ?? 30}
              />
            )}
          </Field>
          <RoomField
            id="group-room"
            name="default_room_id"
            rooms={options.rooms}
            value={initial?.default_room_id}
            {...err("default_room_id")}
          />
        </>
      )}
    </FormDialog>
  );
}

const NEXT_GROUP_STATUS: Record<string, { status: string; label: string; consequence: string }[]> =
  {
    planned: [
      {
        status: "open",
        label: "Abrir turma",
        consequence: "As turmas-disciplina passam a aceitar matrículas e diários.",
      },
    ],
    open: [
      {
        status: "planned",
        label: "Voltar a planejada",
        consequence: "As turmas-disciplina voltam a planejadas.",
      },
      {
        status: "closed",
        label: "Encerrar turma",
        consequence: "A turma e suas turmas-disciplina ficam somente para consulta.",
      },
    ],
  };

/** Transições de situação da turma; as turmas-disciplina acompanham. */
export function ClassGroupActions({ group }: { group: ClassGroup }) {
  const router = useRouter();
  const [target, setTarget] = useState<string | null>(null);
  const { run, pending, error, setError } = useAction();
  const actions = NEXT_GROUP_STATUS[group.status] ?? [];
  const chosen = actions.find((a) => a.status === target);

  async function confirm() {
    const result = await run(() =>
      bff("POST", `curriculum/class-groups/${group.id}/status`, { status: target }),
    );
    if (result.ok) setTarget(null);
  }

  return (
    <span className="inline-flex flex-wrap gap-2">
      {actions.map((a) => (
        <Button
          key={a.status}
          variant={a.status === "open" ? "primary" : "secondary"}
          onClick={() => setTarget(a.status)}
        >
          {a.label}
        </Button>
      ))}
      {group.status === "planned" ? (
        <DeleteGroupButton
          id={group.id}
          name={group.name}
          onDone={() => router.push("/app/turmas")}
        />
      ) : null}
      {chosen ? (
        <ConfirmDialog
          open
          onOpenChange={(value) => {
            if (!value) setTarget(null);
            setError(null);
          }}
          title={`${chosen.label}?`}
          consequence={error ? error.detail : chosen.consequence}
          confirmLabel={chosen.label}
          destructive={chosen.status === "closed"}
          loading={pending}
          onConfirm={confirm}
        />
      ) : null}
    </span>
  );
}

function DeleteGroupButton({ id, name, onDone }: { id: string; name: string; onDone: () => void }) {
  const [open, setOpen] = useState(false);
  const { run, pending, error, setError } = useAction();

  async function confirm() {
    const result = await run(() => bff("DELETE", `curriculum/class-groups/${id}`), {
      refresh: false,
    });
    if (result.ok) {
      setOpen(false);
      onDone();
    }
  }

  return (
    <>
      <Button variant="secondary" onClick={() => setOpen(true)}>
        Excluir turma
      </Button>
      {open ? (
        <ConfirmDialog
          open
          onOpenChange={(value) => {
            setOpen(value);
            setError(null);
          }}
          title={`Excluir ${name}?`}
          consequence={
            error ? error.detail : "A turma e as turmas-disciplina geradas serão excluídas."
          }
          confirmLabel="Excluir"
          destructive
          loading={pending}
          onConfirm={confirm}
        />
      ) : null}
    </>
  );
}

// ------------------------------------------------------------------ ofertas (superior)

export function sectionBody(data: FormData): Record<string, unknown> {
  return {
    academic_period_id: text(data, "academic_period_id"),
    component_id: text(data, "component_id"),
    code: text(data, "code"),
    capacity: optionalNumber(data.get("capacity")),
    shift: text(data, "shift") || "evening",
    room_id: nullable(data, "room_id"),
  };
}

/** Oferta de disciplina no ensino superior (turma-disciplina sem turma-base). */
export function SectionFormDialog({
  unitId,
  options,
  initial,
}: {
  unitId: string;
  options: OfferOptions;
  initial?: Section;
}) {
  const { run, pending, error, setError } = useAction();
  const periods = options.periods.filter((p) => p.education_level === "higher");
  const ready = periods.length > 0 && options.components.length > 0;
  const school = Boolean(initial?.class_group_id);

  async function onSubmit(data: FormData) {
    const body = sectionBody(data);
    const result = await run(() =>
      initial
        ? bff("PUT", `curriculum/sections/${initial.id}`, {
            code: body.code,
            shift: body.shift,
            capacity: body.capacity,
            room_id: body.room_id,
          })
        : bff("POST", "curriculum/sections", { ...body, unit_id: unitId }),
    );
    return result.ok;
  }

  return (
    <FormDialog
      trigger={(open) =>
        initial ? (
          <Button variant="ghost" size="sm" onClick={open} aria-label={`Editar ${initial.code}`}>
            <Pencil aria-hidden="true" />
          </Button>
        ) : (
          <Button onClick={open} disabled={!ready}>
            <Plus aria-hidden="true" />
            Nova oferta
          </Button>
        )
      }
      title={initial ? `Editar ${initial.code}` : "Nova oferta de disciplina"}
      description={
        school
          ? "Vagas em branco seguem as da turma."
          : "A oferta recebe matrículas por disciplina no período."
      }
      submitLabel={initial ? "Salvar" : "Criar oferta"}
      errorTitle="Não foi possível salvar a oferta"
      onSubmit={onSubmit}
      error={error}
      pending={pending}
      reset={() => setError(null)}
    >
      {(err) => (
        <>
          {initial ? null : (
            <>
              <Field id="section-period" label="Período letivo" {...err("academic_period_id")}>
                {(control) => (
                  <Select {...control} name="academic_period_id" defaultValue={periods[0]?.id}>
                    {periods.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name}
                      </option>
                    ))}
                  </Select>
                )}
              </Field>
              <Field id="section-component" label="Disciplina" {...err("component_id")}>
                {(control) => (
                  <Select {...control} name="component_id" defaultValue={options.components[0]?.id}>
                    {options.components.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                  </Select>
                )}
              </Field>
            </>
          )}
          <Field id="section-code" label="Código" hint="Ex.: ADM101-T01" {...err("code")}>
            {(control) => (
              <Input {...control} name="code" defaultValue={initial?.code ?? ""} maxLength={30} />
            )}
          </Field>
          <ShiftField id="section-shift" value={initial?.shift ?? "evening"} {...err("shift")} />
          <Field id="section-capacity" label="Vagas" optional={school} {...err("capacity")}>
            {(control) => (
              <Input
                {...control}
                name="capacity"
                type="number"
                min={1}
                max={1000}
                defaultValue={initial ? (initial.capacity ?? "") : 50}
              />
            )}
          </Field>
          {school ? null : (
            <RoomField
              id="section-room"
              name="room_id"
              rooms={options.rooms}
              value={initial?.room_id}
              {...err("room_id")}
            />
          )}
        </>
      )}
    </FormDialog>
  );
}

/** Ações de situação de uma turma-disciplina: superior segue o ciclo; básica só cancela. */
export function SectionStatusButton({ section }: { section: Section }) {
  const [open, setOpen] = useState(false);
  const { run, pending, error, setError } = useAction();
  const school = Boolean(section.class_group_id);
  const next = school
    ? section.status === "cancelled"
      ? null
      : { status: "cancelled", label: "Cancelar oferta" }
    : section.status === "planned"
      ? { status: "open", label: "Abrir" }
      : section.status === "open"
        ? { status: "closed", label: "Encerrar" }
        : null;
  if (!next) return null;

  async function confirm() {
    const result = await run(() =>
      bff("POST", `curriculum/sections/${section.id}/status`, { status: next?.status }),
    );
    if (result.ok) setOpen(false);
  }

  return (
    <>
      <Button variant="ghost" size="sm" onClick={() => setOpen(true)}>
        {next.label}
      </Button>
      {open ? (
        <ConfirmDialog
          open
          onOpenChange={(value) => {
            setOpen(value);
            setError(null);
          }}
          title={`${next.label} ${section.code}?`}
          consequence={
            error
              ? error.detail
              : next.status === "cancelled"
                ? "A disciplina deixa de ser ofertada nesta turma."
                : "A situação da oferta será alterada."
          }
          confirmLabel={next.label}
          destructive={next.status !== "open"}
          loading={pending}
          onConfirm={confirm}
        />
      ) : null}
    </>
  );
}

export function SectionDeleteButton({ section }: { section: Section }) {
  if (section.class_group_id || section.status !== "planned") return null;
  return (
    <DeleteButton
      path={`curriculum/sections/${section.id}`}
      name={section.code}
      consequence="A oferta planejada será excluída."
    />
  );
}

// ------------------------------------------------------------------ alocação docente

export function assignmentBody(data: FormData): Record<string, unknown> {
  return {
    teacher_id: text(data, "teacher_id"),
    role: text(data, "role") || "lead",
    valid_from: nullable(data, "valid_from"),
    valid_until: nullable(data, "valid_until"),
    weekly_hours: optionalDecimal(data.get("weekly_hours")),
  };
}

/** Alocação de professor na turma-disciplina (base do escopo do professor, RN-ACA-006). */
export function AssignmentDialog({
  section,
  teachers,
  initial,
}: {
  section: Section;
  teachers: OfferOptions["teachers"];
  initial?: Assignment;
}) {
  const { run, pending, error, setError } = useAction();

  async function onSubmit(data: FormData) {
    const body = assignmentBody(data);
    const result = await run(() =>
      initial
        ? bff("PUT", `curriculum/assignments/${initial.id}`, body)
        : bff("POST", `curriculum/sections/${section.id}/assignments`, body),
    );
    return result.ok;
  }

  return (
    <FormDialog
      trigger={(open) =>
        initial ? (
          <Button
            variant="ghost"
            size="sm"
            onClick={open}
            aria-label={`Editar alocação de ${initial.teacher_name}`}
          >
            <Pencil aria-hidden="true" />
          </Button>
        ) : (
          <Button
            variant="ghost"
            size="sm"
            onClick={open}
            disabled={teachers.length === 0}
            aria-label={`Alocar professor em ${section.code}`}
          >
            <UserPlus aria-hidden="true" />
          </Button>
        )
      }
      title={initial ? "Editar alocação" : `Alocar professor — ${section.code}`}
      description="Sem datas, a alocação vale para todo o período letivo."
      submitLabel={initial ? "Salvar" : "Alocar"}
      errorTitle="Não foi possível salvar a alocação"
      onSubmit={onSubmit}
      error={error}
      pending={pending}
      reset={() => setError(null)}
    >
      {(err) => (
        <>
          <Field id="assignment-teacher" label="Professor" {...err("teacher_id")}>
            {(control) => (
              <Select
                {...control}
                name="teacher_id"
                defaultValue={initial?.teacher_id ?? teachers[0]?.id}
              >
                {teachers.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field id="assignment-role" label="Papel" {...err("role")}>
            {(control) => (
              <Select {...control} name="role" defaultValue={initial?.role ?? "lead"}>
                {TEACHING_ROLES.map((r) => (
                  <option key={r.value} value={r.value}>
                    {r.label}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field id="assignment-from" label="Início" optional {...err("valid_from")}>
            {(control) => (
              <Input
                {...control}
                name="valid_from"
                type="date"
                defaultValue={initial?.valid_from ?? ""}
              />
            )}
          </Field>
          <Field id="assignment-until" label="Fim" optional {...err("valid_until")}>
            {(control) => (
              <Input
                {...control}
                name="valid_until"
                type="date"
                defaultValue={initial?.valid_until ?? ""}
              />
            )}
          </Field>
          <Field
            id="assignment-hours"
            label="Horas semanais"
            optional
            {...err("weekly_hours")}
            className="sm:col-span-2"
          >
            {(control) => (
              <Input
                {...control}
                name="weekly_hours"
                inputMode="decimal"
                defaultValue={initial?.weekly_hours ?? ""}
              />
            )}
          </Field>
        </>
      )}
    </FormDialog>
  );
}

export function AssignmentDeleteButton({ assignment }: { assignment: Assignment }) {
  return (
    <DeleteButton
      path={`curriculum/assignments/${assignment.id}`}
      name={`a alocação de ${assignment.teacher_name}`}
      consequence="O professor deixa de ter acesso a esta turma-disciplina."
    />
  );
}
