"use client";

import { Link2, Pencil, Plus, Trash2, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { optionalError } from "@/components/access/invite-user-dialog";
import { FormError } from "@/components/curriculum/catalog";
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
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import {
  ASSESSMENT_TYPES,
  assessmentLabel,
  COMPONENT_KINDS,
  componentKindLabel,
  formatCredits,
  formatHours,
  optionalDecimal,
  optionalNumber,
  REQUISITE_KINDS,
  requisiteKindLabel,
} from "@/lib/curriculum";

type Detail = components["schemas"]["CurriculumDetail"];
type Level = components["schemas"]["Level"];
type Component = components["schemas"]["Component"];
type Subject = components["schemas"]["Subject"];

export interface EditorProps {
  curriculum: Detail;
  level: string;
  canManage: boolean;
}

const isHigher = (level: string) => level === "higher";

// ------------------------------------------------------------------ cabeçalho e ações

/** Dados gerais da matriz em rascunho. */
export function CurriculumHeaderDialog({
  curriculum,
  level,
}: {
  curriculum: Detail;
  level: string;
}) {
  const [open, setOpen] = useState(false);
  const { run, pending, error, setError } = useAction();
  const err = (name: string) => optionalError(error?.fieldErrors[name]);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const body = {
      code: String(data.get("code") ?? "").trim(),
      valid_from_year: Number(data.get("valid_from_year") ?? 0),
      lesson_duration_minutes: Number(data.get("lesson_duration_minutes") ?? 50),
      min_credits_per_period: optionalNumber(data.get("min_credits_per_period")),
      max_credits_per_period: optionalNumber(data.get("max_credits_per_period")),
    };
    const result = await run(() => bff("PUT", `curriculum/curricula/${curriculum.id}`, body));
    if (result.ok) setOpen(false);
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(value) => {
        setOpen(value);
        setError(null);
      }}
    >
      <Button variant="secondary" onClick={() => setOpen(true)}>
        <Pencil aria-hidden="true" />
        Editar dados
      </Button>
      <DialogContent>
        <DialogTitle>Dados da matriz</DialogTitle>
        <DialogDescription>Só a matriz em rascunho pode ser alterada.</DialogDescription>
        <form onSubmit={onSubmit} noValidate className="grid gap-4 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <FormError error={error} title="Não foi possível salvar" />
          </div>
          <Field id="header-code" label="Código" {...err("code")}>
            {(control) => (
              <Input {...control} name="code" defaultValue={curriculum.code} maxLength={30} />
            )}
          </Field>
          <Field id="header-year" label="Vigência a partir de" {...err("valid_from_year")}>
            {(control) => (
              <Input
                {...control}
                name="valid_from_year"
                type="number"
                defaultValue={curriculum.valid_from_year}
              />
            )}
          </Field>
          <Field
            id="header-lesson"
            label="Duração da hora-aula (min)"
            {...err("lesson_duration_minutes")}
          >
            {(control) => (
              <Input
                {...control}
                name="lesson_duration_minutes"
                type="number"
                defaultValue={curriculum.lesson_duration_minutes}
              />
            )}
          </Field>
          {isHigher(level) ? (
            <>
              <Field
                id="header-min"
                label="Mínimo de créditos por período"
                optional
                {...err("min_credits_per_period")}
              >
                {(control) => (
                  <Input
                    {...control}
                    name="min_credits_per_period"
                    type="number"
                    min={0}
                    defaultValue={curriculum.min_credits_per_period ?? ""}
                  />
                )}
              </Field>
              <Field
                id="header-max"
                label="Máximo de créditos por período"
                optional
                {...err("max_credits_per_period")}
              >
                {(control) => (
                  <Input
                    {...control}
                    name="max_credits_per_period"
                    type="number"
                    min={0}
                    defaultValue={curriculum.max_credits_per_period ?? ""}
                  />
                )}
              </Field>
            </>
          ) : null}
          <div className="flex justify-end gap-2 sm:col-span-2">
            <Button variant="secondary" onClick={() => setOpen(false)}>
              Cancelar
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

type ActionKey = "activate" | "retire" | "new-version" | "delete";

const ACTIONS: Record<ActionKey, { label: string; consequence: string; destructive?: boolean }> = {
  activate: {
    label: "Ativar matriz",
    consequence:
      "A matriz passa a valer para novos alunos e não poderá mais ser alterada. Mudanças futuras exigem nova versão.",
  },
  retire: {
    label: "Descontinuar",
    consequence:
      "A matriz deixa de receber ingressantes. Quem já está nela continua até concluir. Não é possível reativar.",
  },
  "new-version": {
    label: "Criar nova versão",
    consequence:
      "É criado um rascunho com cópia dos níveis, disciplinas e requisitos. Esta versão não muda.",
  },
  delete: {
    label: "Excluir rascunho",
    consequence: "O rascunho e tudo o que foi cadastrado nele serão excluídos.",
    destructive: true,
  },
};

/** Ativar, descontinuar, nova versão e exclusão do rascunho, conforme a situação. */
export function CurriculumActions({ curriculum }: { curriculum: Detail }) {
  const router = useRouter();
  const [target, setTarget] = useState<ActionKey | null>(null);
  const { run, pending, error, setError } = useAction();
  const available: ActionKey[] =
    curriculum.status === "draft"
      ? ["activate", "delete"]
      : curriculum.status === "active"
        ? ["new-version", "retire"]
        : ["new-version"];

  async function confirm() {
    if (!target) return;
    if (target === "delete") {
      const result = await run(() => bff("DELETE", `curriculum/curricula/${curriculum.id}`), {
        refresh: false,
      });
      if (result.ok) router.push(`/app/cursos/${curriculum.program.id}`);
      return;
    }
    const result = await run<Detail>(() =>
      bff("POST", `curriculum/curricula/${curriculum.id}/${target}`),
    );
    if (result.ok) {
      setTarget(null);
      if (target === "new-version") router.push(`/app/matrizes/${result.data.id}`);
    }
  }

  const blocked = curriculum.status === "draft" && curriculum.activation_issues.length > 0;
  const current = target ? ACTIONS[target] : null;
  const failure = error
    ? [error.detail, ...Object.values(error.fieldErrors)].filter(Boolean).join(" ")
    : "";

  return (
    <>
      {available.map((key) => (
        <Button
          key={key}
          variant={key === "activate" ? "primary" : key === "delete" ? "danger" : "secondary"}
          disabled={key === "activate" && blocked}
          onClick={() => setTarget(key)}
        >
          {ACTIONS[key].label}
        </Button>
      ))}
      {current ? (
        <ConfirmDialog
          open
          onOpenChange={(value) => {
            if (!value) {
              setTarget(null);
              setError(null);
            }
          }}
          title={`${current.label}?`}
          consequence={failure || current.consequence}
          confirmLabel={current.label}
          destructive={current.destructive ?? false}
          loading={pending}
          onConfirm={confirm}
        />
      ) : null}
    </>
  );
}

// ------------------------------------------------------------------ níveis

function LevelDialog({
  curriculumId,
  level,
  nextSequence,
  higher,
}: {
  curriculumId: string;
  level?: Level;
  nextSequence: number;
  higher: boolean;
}) {
  const [open, setOpen] = useState(false);
  const { run, pending, error, setError } = useAction();
  const err = (name: string) => optionalError(error?.fieldErrors[name]);
  const noun = higher ? "período" : "série ou ano";

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const body = {
      sequence: Number(data.get("sequence") ?? 0),
      name: String(data.get("name") ?? "").trim(),
      reference_age: optionalNumber(data.get("reference_age")),
    };
    const result = await run(() =>
      level
        ? bff("PUT", `curriculum/levels/${level.id}`, body)
        : bff("POST", `curriculum/curricula/${curriculumId}/levels`, body),
    );
    if (result.ok) setOpen(false);
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(value) => {
        setOpen(value);
        setError(null);
      }}
    >
      {level ? (
        <Button
          variant="ghost"
          size="sm"
          onClick={() => setOpen(true)}
          aria-label={`Editar ${level.name}`}
        >
          <Pencil aria-hidden="true" />
        </Button>
      ) : (
        <Button variant="secondary" onClick={() => setOpen(true)}>
          <Plus aria-hidden="true" />
          {higher ? "Adicionar período" : "Adicionar série ou ano"}
        </Button>
      )}
      <DialogContent>
        <DialogTitle>{level ? `Editar ${level.name}` : `Novo ${noun}`}</DialogTitle>
        <DialogDescription>A ordem define a sequência de progressão do aluno.</DialogDescription>
        <form onSubmit={onSubmit} noValidate className="grid gap-4 sm:grid-cols-3">
          <div className="sm:col-span-3">
            <FormError error={error} title="Não foi possível salvar" />
          </div>
          <Field id="level-seq" label="Ordem" {...err("sequence")}>
            {(control) => (
              <Input
                {...control}
                name="sequence"
                type="number"
                min={1}
                defaultValue={level?.sequence ?? nextSequence}
              />
            )}
          </Field>
          <Field
            id="level-name"
            label="Nome"
            hint={higher ? "Ex.: 1º período" : "Ex.: 1º ano"}
            {...err("name")}
          >
            {(control) => (
              <Input {...control} name="name" defaultValue={level?.name ?? ""} maxLength={60} />
            )}
          </Field>
          <Field id="level-age" label="Idade de referência" optional {...err("reference_age")}>
            {(control) => (
              <Input
                {...control}
                name="reference_age"
                type="number"
                min={0}
                max={99}
                defaultValue={level?.reference_age ?? ""}
              />
            )}
          </Field>
          <div className="flex justify-end gap-2 sm:col-span-3">
            <Button variant="secondary" onClick={() => setOpen(false)}>
              Cancelar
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

function RemoveButton({ path, label }: { path: string; label: string }) {
  const { run, pending, error } = useAction();
  return (
    <span className="inline-flex items-center gap-2">
      <Button
        variant="ghost"
        size="sm"
        loading={pending}
        aria-label={label}
        onClick={() => void run(() => bff("DELETE", path))}
      >
        <Trash2 aria-hidden="true" />
      </Button>
      {error ? (
        <span role="alert" className="text-danger text-xs">
          {error.detail}
        </span>
      ) : null}
    </span>
  );
}

// ------------------------------------------------------------------ disciplinas da matriz

function ComponentDialog({
  curriculum,
  level,
  subjects,
  component,
}: {
  curriculum: Detail;
  level: string;
  subjects: readonly Subject[];
  component?: Component;
}) {
  const [open, setOpen] = useState(false);
  const { run, pending, error, setError } = useAction();
  const err = (name: string) => optionalError(error?.fieldErrors[name]);
  const higher = isHigher(level);
  const used = new Set(curriculum.components.map((c) => c.subject.id));
  const options = subjects.filter(
    (s) => s.id === component?.subject.id || (s.is_active && !used.has(s.id)),
  );

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const levelId = String(data.get("level_id") ?? "");
    const body = {
      subject_id: String(data.get("subject_id") ?? ""),
      level_id: levelId || null,
      workload_hours: optionalDecimal(data.get("workload_hours")) ?? "",
      credits: optionalDecimal(data.get("credits")),
      kind: String(data.get("kind") ?? "mandatory"),
      assessment_type: String(data.get("assessment_type") ?? "numeric"),
      counts_for_attendance: data.get("counts_for_attendance") !== null,
    };
    const result = await run(() =>
      component
        ? bff("PUT", `curriculum/components/${component.id}`, body)
        : bff("POST", `curriculum/curricula/${curriculum.id}/components`, body),
    );
    if (result.ok) setOpen(false);
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(value) => {
        setOpen(value);
        setError(null);
      }}
    >
      {component ? (
        <Button
          variant="ghost"
          size="sm"
          onClick={() => setOpen(true)}
          aria-label={`Editar ${component.subject.name}`}
        >
          <Pencil aria-hidden="true" />
        </Button>
      ) : (
        <Button onClick={() => setOpen(true)} disabled={curriculum.levels.length === 0}>
          <Plus aria-hidden="true" />
          Adicionar disciplina
        </Button>
      )}
      <DialogContent>
        <DialogTitle>
          {component ? `Editar ${component.subject.name}` : "Nova disciplina na matriz"}
        </DialogTitle>
        <DialogDescription>
          {options.length === 0
            ? "Todas as disciplinas ativas do catálogo já estão nesta matriz."
            : "A disciplina vem do catálogo. Cadastre novas em Disciplinas."}
        </DialogDescription>
        <form onSubmit={onSubmit} noValidate className="grid gap-4 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <FormError error={error} title="Não foi possível salvar" />
          </div>
          <Field id="component-subject" label="Disciplina" {...err("subject_id")}>
            {(control) => (
              <Select
                {...control}
                name="subject_id"
                defaultValue={component?.subject.id ?? options[0]?.id}
              >
                {options.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.code} — {s.name}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field
            id="component-level"
            label={higher ? "Período ideal" : "Série ou ano"}
            {...err("level_id")}
          >
            {(control) => (
              <Select
                {...control}
                name="level_id"
                defaultValue={component?.level_id ?? curriculum.levels[0]?.id ?? ""}
              >
                {curriculum.levels.map((l) => (
                  <option key={l.id} value={l.id}>
                    {l.name}
                  </option>
                ))}
                {higher ? <option value="">Sem período (optativa)</option> : null}
              </Select>
            )}
          </Field>
          <Field id="component-hours" label="Carga horária (h)" {...err("workload_hours")}>
            {(control) => (
              <Input
                {...control}
                name="workload_hours"
                inputMode="decimal"
                defaultValue={component ? formatCredits(component.workload_hours) : ""}
              />
            )}
          </Field>
          {higher ? (
            <Field id="component-credits" label="Créditos" {...err("credits")}>
              {(control) => (
                <Input
                  {...control}
                  name="credits"
                  inputMode="decimal"
                  defaultValue={component?.credits ? formatCredits(component.credits) : ""}
                />
              )}
            </Field>
          ) : null}
          <Field id="component-kind" label="Tipo" {...err("kind")}>
            {(control) => (
              <Select {...control} name="kind" defaultValue={component?.kind ?? "mandatory"}>
                {COMPONENT_KINDS.filter((k) => higher || k.value !== "optional").map((k) => (
                  <option key={k.value} value={k.value}>
                    {k.label}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field id="component-assessment" label="Avaliação" {...err("assessment_type")}>
            {(control) => (
              <Select
                {...control}
                name="assessment_type"
                defaultValue={component?.assessment_type ?? "numeric"}
              >
                {ASSESSMENT_TYPES.map((a) => (
                  <option key={a.value} value={a.value}>
                    {a.label}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <label className="flex items-center gap-2 text-sm sm:col-span-2">
            <input
              type="checkbox"
              name="counts_for_attendance"
              defaultChecked={component?.counts_for_attendance ?? true}
              className="size-4"
            />
            Entra no cálculo de frequência
          </label>
          <div className="flex justify-end gap-2 sm:col-span-2">
            <Button variant="secondary" onClick={() => setOpen(false)}>
              Cancelar
            </Button>
            <Button type="submit" loading={pending} disabled={options.length === 0}>
              Salvar
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function RequisiteDialog({ curriculum, component }: { curriculum: Detail; component: Component }) {
  const [open, setOpen] = useState(false);
  const { run, pending, error, setError } = useAction();
  const taken = new Set(component.requisites.map((r) => r.required_id));
  const options = curriculum.components.filter((c) => c.id !== component.id && !taken.has(c.id));

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const result = await run(() =>
      bff("POST", `curriculum/components/${component.id}/requisites`, {
        required_id: String(data.get("required_id") ?? ""),
        kind: String(data.get("kind") ?? "prerequisite"),
      }),
    );
    if (result.ok) setOpen(false);
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(value) => {
        setOpen(value);
        setError(null);
      }}
    >
      <Button
        variant="ghost"
        size="sm"
        onClick={() => setOpen(true)}
        disabled={options.length === 0}
        aria-label={`Adicionar requisito a ${component.subject.name}`}
      >
        <Link2 aria-hidden="true" />
      </Button>
      <DialogContent>
        <DialogTitle>Requisito de {component.subject.name}</DialogTitle>
        <DialogDescription>
          Pré-requisito deve ser cursado antes; correquisito, no mesmo período ou antes.
        </DialogDescription>
        <form onSubmit={onSubmit} noValidate className="grid gap-4 sm:grid-cols-2">
          <div className="sm:col-span-2">
            {error ? (
              <InlineAlert tone="danger" title="Não foi possível salvar">
                {error.fieldErrors.required_id ?? error.detail}
              </InlineAlert>
            ) : null}
          </div>
          <Field id="requisite-required" label="Disciplina exigida">
            {(control) => (
              <Select {...control} name="required_id" defaultValue={options[0]?.id}>
                {options.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.subject.code} — {c.subject.name}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field id="requisite-kind" label="Tipo">
            {(control) => (
              <Select {...control} name="kind" defaultValue="prerequisite">
                {REQUISITE_KINDS.map((k) => (
                  <option key={k.value} value={k.value}>
                    {k.label}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <div className="flex justify-end gap-2 sm:col-span-2">
            <Button variant="secondary" onClick={() => setOpen(false)}>
              Cancelar
            </Button>
            <Button type="submit" loading={pending}>
              Adicionar
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function RequisiteList({
  curriculum,
  component,
  editable,
}: {
  curriculum: Detail;
  component: Component;
  editable: boolean;
}) {
  if (component.requisites.length === 0) return <span className="text-text-muted">—</span>;
  const names = new Map(curriculum.components.map((c) => [c.id, c.subject.name]));
  return (
    <ul className="flex flex-col gap-1">
      {component.requisites.map((r) => (
        <li key={r.id} className="flex items-center gap-1 text-xs">
          <span>
            {requisiteKindLabel(r.kind)}: {names.get(r.required_id) ?? "—"}
          </span>
          {editable ? <RemoveRequisite id={r.id} /> : null}
        </li>
      ))}
    </ul>
  );
}

function RemoveRequisite({ id }: { id: string }) {
  const { run, pending } = useAction();
  return (
    <Button
      variant="ghost"
      size="sm"
      loading={pending}
      aria-label="Remover requisito"
      onClick={() => void run(() => bff("DELETE", `curriculum/requisites/${id}`))}
    >
      <X aria-hidden="true" />
    </Button>
  );
}

/** Níveis e disciplinas da matriz, agrupados por nível; edição só no rascunho. */
export function CurriculumEditor({
  curriculum,
  level,
  canManage,
  subjects,
}: EditorProps & { subjects: readonly Subject[] }) {
  const higher = isHigher(level);
  const editable = canManage && curriculum.status === "draft";
  const nextSequence = Math.max(0, ...curriculum.levels.map((l) => l.sequence)) + 1;
  const groups: Array<{ key: string; title: string; level?: Level; items: Component[] }> = [
    ...curriculum.levels.map((l) => ({
      key: l.id,
      title: l.name,
      level: l,
      items: curriculum.components.filter((c) => c.level_id === l.id),
    })),
  ];
  const loose = curriculum.components.filter((c) => c.level_id === null);
  if (loose.length > 0) groups.push({ key: "none", title: "Sem período ideal", items: loose });

  return (
    <section aria-labelledby="matrix-title" className="flex flex-col gap-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="matrix-title" className="text-lg font-semibold">
          {higher ? "Períodos e disciplinas" : "Séries, anos e disciplinas"}
        </h2>
        {editable ? (
          <div className="flex flex-wrap gap-2">
            <LevelDialog curriculumId={curriculum.id} nextSequence={nextSequence} higher={higher} />
            <ComponentDialog curriculum={curriculum} level={level} subjects={subjects} />
          </div>
        ) : null}
      </div>
      {groups.length === 0 ? (
        <p className="text-text-muted text-sm">
          {higher
            ? "Nenhum período cadastrado. Comece pelos períodos da matriz."
            : "Nenhuma série ou ano cadastrado. Comece pelas séries ou anos da matriz."}
        </p>
      ) : null}
      {groups.map((group) => {
        const hours = group.items.reduce((sum, c) => sum + Number(c.workload_hours), 0);
        return (
          <div key={group.key} className="flex flex-col gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <h3 className="font-medium">{group.title}</h3>
              <span className="text-text-muted text-sm">
                {group.items.length} disciplina(s) · {formatHours(String(hours))}
                {group.level?.reference_age != null
                  ? ` · idade de referência ${group.level.reference_age} anos`
                  : ""}
              </span>
              {editable && group.level ? (
                <span className="ml-auto inline-flex items-center">
                  <LevelDialog
                    curriculumId={curriculum.id}
                    level={group.level}
                    nextSequence={nextSequence}
                    higher={higher}
                  />
                  <RemoveButton
                    path={`curriculum/levels/${group.level.id}`}
                    label={`Excluir ${group.level.name}`}
                  />
                </span>
              ) : null}
            </div>
            {group.items.length === 0 ? (
              <p className="text-text-muted text-sm">Nenhuma disciplina neste nível.</p>
            ) : (
              <Table caption={`Disciplinas de ${group.title}`}>
                <THead>
                  <tr>
                    <Th>Disciplina</Th>
                    <Th>Carga</Th>
                    {higher ? <Th>Créditos</Th> : null}
                    <Th>Tipo</Th>
                    <Th>Avaliação</Th>
                    {higher ? <Th>Requisitos</Th> : null}
                    {editable ? <Th>Ações</Th> : null}
                  </tr>
                </THead>
                <TBody>
                  {group.items.map((c) => (
                    <tr key={c.id}>
                      <Td>
                        <span className="font-medium">{c.subject.name}</span>
                        <span className="text-text-muted block text-xs">{c.subject.code}</span>
                      </Td>
                      <Td>{formatHours(c.workload_hours)}</Td>
                      {higher ? <Td>{formatCredits(c.credits)}</Td> : null}
                      <Td>{componentKindLabel(c.kind)}</Td>
                      <Td>
                        {assessmentLabel(c.assessment_type)}
                        {c.counts_for_attendance ? null : (
                          <span className="text-text-muted block text-xs">sem frequência</span>
                        )}
                      </Td>
                      {higher ? (
                        <Td>
                          <RequisiteList
                            curriculum={curriculum}
                            component={c}
                            editable={editable}
                          />
                        </Td>
                      ) : null}
                      {editable ? (
                        <Td>
                          <span className="inline-flex items-center">
                            <ComponentDialog
                              curriculum={curriculum}
                              level={level}
                              subjects={subjects}
                              component={c}
                            />
                            {higher ? (
                              <RequisiteDialog curriculum={curriculum} component={c} />
                            ) : null}
                            <RemoveButton
                              path={`curriculum/components/${c.id}`}
                              label={`Remover ${c.subject.name}`}
                            />
                          </span>
                        </Td>
                      ) : null}
                    </tr>
                  ))}
                </TBody>
              </Table>
            )}
          </div>
        );
      })}
    </section>
  );
}
