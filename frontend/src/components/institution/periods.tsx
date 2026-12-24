"use client";

import { Pencil, Plus, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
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
import { bff, type BffError } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { formatDate } from "@/lib/format";
import {
  EDUCATION_LEVELS,
  gradingStatus,
  PERIOD_KINDS,
  periodTransitions,
  WEEKDAYS,
} from "@/lib/institution";

type Period = components["schemas"]["PeriodDetail"];
type GradingPeriod = components["schemas"]["GradingPeriod"];
type UnitOption = components["schemas"]["UnitOption"];

function FormError({ error, title }: { error: BffError | null; title: string }) {
  if (!error || Object.keys(error.fieldErrors).length > 0) return null;
  return (
    <InlineAlert tone="danger" title={title}>
      {error.detail}
    </InlineAlert>
  );
}

/** Corpo do cadastro de período a partir do formulário. */
export function periodBody(data: FormData): Record<string, unknown> {
  return {
    unit_id: String(data.get("unit_id") ?? ""),
    education_level: String(data.get("education_level") ?? "basic"),
    kind: String(data.get("kind") ?? "annual"),
    name: String(data.get("name") ?? "").trim(),
    year: Number(data.get("year") ?? 0),
    sequence: Number(data.get("sequence") ?? 1),
    start_date: String(data.get("start_date") ?? ""),
    end_date: String(data.get("end_date") ?? ""),
    school_weekdays: data.getAll("school_weekdays").map(Number),
  };
}

export interface PeriodFormDialogProps {
  units: readonly UnitOption[];
  initial?: Period;
}

/** Cadastro e edição de período letivo (HU-NUC-002). Unidade e nível não mudam depois. */
export function PeriodFormDialog({ units, initial }: PeriodFormDialogProps) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const { run, pending, error, setError } = useAction();

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const body = periodBody(new FormData(event.currentTarget));
    if (initial) {
      body.unit_id = initial.unit_id;
      body.education_level = initial.education_level;
    }
    const result = await run<Period>(() =>
      initial
        ? bff("PUT", `institution/periods/${initial.id}`, body)
        : bff("POST", "institution/periods", body),
    );
    if (result.ok) {
      setOpen(false);
      if (!initial) router.push(`/app/periodos/${result.data.id}`);
    }
  }

  const err = (name: string) => optionalError(error?.fieldErrors[name]);
  const weekdays = initial?.school_weekdays ?? [1, 2, 3, 4, 5];

  return (
    <Dialog
      open={open}
      onOpenChange={(value) => {
        setOpen(value);
        setError(null);
      }}
    >
      {initial ? (
        <Button variant="secondary" onClick={() => setOpen(true)}>
          <Pencil aria-hidden="true" />
          Editar período
        </Button>
      ) : (
        <Button onClick={() => setOpen(true)} disabled={units.length === 0}>
          <Plus aria-hidden="true" />
          Novo período
        </Button>
      )}
      <DialogContent>
        <DialogTitle>{initial ? "Editar período letivo" : "Novo período letivo"}</DialogTitle>
        <DialogDescription>
          Períodos da mesma unidade e nível de ensino não podem ter datas sobrepostas.
        </DialogDescription>
        <form onSubmit={onSubmit} noValidate className="grid gap-4 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <FormError error={error} title="Não foi possível salvar" />
          </div>
          {initial ? null : (
            <>
              <Field id="period-unit" label="Unidade" {...err("unit_id")}>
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
              <Field id="period-level" label="Nível de ensino" {...err("education_level")}>
                {(control) => (
                  <Select {...control} name="education_level" defaultValue="basic">
                    {EDUCATION_LEVELS.map((l) => (
                      <option key={l.value} value={l.value}>
                        {l.label}
                      </option>
                    ))}
                  </Select>
                )}
              </Field>
            </>
          )}
          <Field id="period-name" label="Nome" hint="Ex.: 2027 ou 2027.1" {...err("name")}>
            {(control) => (
              <Input {...control} name="name" defaultValue={initial?.name ?? ""} maxLength={40} />
            )}
          </Field>
          <Field id="period-kind" label="Periodicidade" {...err("kind")}>
            {(control) => (
              <Select {...control} name="kind" defaultValue={initial?.kind ?? "annual"}>
                {PERIOD_KINDS.map((k) => (
                  <option key={k.value} value={k.value}>
                    {k.label}
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <Field id="period-year" label="Ano" {...err("year")}>
            {(control) => (
              <Input
                {...control}
                name="year"
                type="number"
                min={2000}
                max={2100}
                defaultValue={initial?.year ?? new Date().getFullYear() + 1}
              />
            )}
          </Field>
          <Field
            id="period-seq"
            label="Sequência no ano"
            hint="1 para anual; 1 ou 2 para semestral"
            {...err("sequence")}
          >
            {(control) => (
              <Input
                {...control}
                name="sequence"
                type="number"
                min={1}
                max={12}
                defaultValue={initial?.sequence ?? 1}
              />
            )}
          </Field>
          <Field id="period-start" label="Início" {...err("start_date")}>
            {(control) => (
              <Input
                {...control}
                name="start_date"
                type="date"
                defaultValue={initial?.start_date ?? ""}
              />
            )}
          </Field>
          <Field id="period-end" label="Fim" {...err("end_date")}>
            {(control) => (
              <Input
                {...control}
                name="end_date"
                type="date"
                defaultValue={initial?.end_date ?? ""}
              />
            )}
          </Field>
          <fieldset className="flex flex-col gap-2 sm:col-span-2">
            <legend className="text-sm font-medium">Dias da semana letivos</legend>
            <div className="flex flex-wrap gap-3">
              {WEEKDAYS.map((d) => (
                <label key={d.value} className="flex items-center gap-1.5 text-sm">
                  <input
                    type="checkbox"
                    name="school_weekdays"
                    value={d.value}
                    defaultChecked={weekdays.includes(d.value)}
                    className="size-4"
                  />
                  <span aria-hidden="true">{d.short}</span>
                  <span className="sr-only">{d.label}</span>
                </label>
              ))}
            </div>
            {error?.fieldErrors.school_weekdays ? (
              <p role="alert" className="text-danger text-sm font-medium">
                {error.fieldErrors.school_weekdays}
              </p>
            ) : null}
          </fieldset>
          <div className="flex justify-end gap-2 sm:col-span-2">
            <Button variant="secondary" onClick={() => setOpen(false)}>
              Cancelar
            </Button>
            <Button type="submit" loading={pending}>
              {initial ? "Salvar" : "Cadastrar período"}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export interface PeriodStatusActionsProps {
  periodId: string;
  status: string;
  canReopen: boolean;
}

const CONSEQUENCES: Record<string, string> = {
  in_progress:
    "O período passa a valer para lançamentos acadêmicos. Só pode haver um período em andamento por unidade e nível.",
  closed:
    "O período deixa de aceitar alterações e lançamentos. Reabrir depende da Direção, com justificativa registrada.",
};

/** Iniciar, encerrar e reabrir o período (RN-NUC-001 e RN-NUC-004). */
export function PeriodStatusActions({ periodId, status, canReopen }: PeriodStatusActionsProps) {
  const [target, setTarget] = useState<{ target: string; label: string; reopen: boolean } | null>(
    null,
  );
  const [reason, setReason] = useState("");
  const { run, pending, error, setError } = useAction();
  const transitions = periodTransitions(status, canReopen);

  async function confirm() {
    if (!target) return;
    const result = await run(() =>
      bff("POST", `institution/periods/${periodId}/status`, {
        status: target.target,
        reason: reason.trim(),
      }),
    );
    if (result.ok) {
      setTarget(null);
      setReason("");
    }
  }

  function close() {
    setTarget(null);
    setReason("");
    setError(null);
  }

  return (
    <>
      {transitions.map((t) => (
        <Button
          key={t.label}
          variant={t.target === "closed" ? "secondary" : "primary"}
          onClick={() => setTarget(t)}
        >
          {t.label}
        </Button>
      ))}
      {target && !target.reopen ? (
        <ConfirmDialog
          open
          onOpenChange={(value) => (value ? undefined : close())}
          title={`${target.label}?`}
          consequence={CONSEQUENCES[target.target] ?? ""}
          confirmLabel={target.label}
          loading={pending}
          onConfirm={confirm}
        />
      ) : null}
      {target?.reopen ? (
        <Dialog open onOpenChange={(value) => (value ? undefined : close())}>
          <DialogContent>
            <DialogTitle>Reabrir período encerrado</DialogTitle>
            <DialogDescription>
              A reabertura permite novas alterações e lançamentos. A justificativa fica registrada
              na auditoria.
            </DialogDescription>
            <form
              noValidate
              className="flex flex-col gap-4"
              onSubmit={(event) => {
                event.preventDefault();
                void confirm();
              }}
            >
              <FormError error={error} title="Não foi possível reabrir" />
              <Field
                id="reopen-reason"
                label="Justificativa"
                hint="Mínimo de 10 caracteres"
                {...optionalError(error?.fieldErrors.reason)}
              >
                {(control) => (
                  <textarea
                    {...control}
                    value={reason}
                    onChange={(e) => setReason(e.target.value)}
                    maxLength={500}
                    rows={3}
                    className="border-text-muted/75 bg-surface text-text aria-[invalid=true]:border-danger w-full rounded-md border px-3 py-2 text-base"
                  />
                )}
              </Field>
              <div className="flex justify-end gap-2">
                <Button variant="secondary" onClick={close}>
                  Cancelar
                </Button>
                <Button type="submit" loading={pending}>
                  Reabrir período
                </Button>
              </div>
            </form>
          </DialogContent>
        </Dialog>
      ) : null}
      {error && target && !target.reopen ? (
        <p role="alert" className="text-danger text-sm font-medium">
          {error.detail}
        </p>
      ) : null}
    </>
  );
}

/** Corpo do cadastro de etapa a partir do formulário. */
export function gradingBody(data: FormData): Record<string, unknown> {
  return {
    sequence: Number(data.get("sequence") ?? 1),
    name: String(data.get("name") ?? "").trim(),
    start_date: String(data.get("start_date") ?? ""),
    end_date: String(data.get("end_date") ?? ""),
    entry_deadline: String(data.get("entry_deadline") ?? ""),
    is_final_assessment: data.get("is_final_assessment") === "on",
    status: String(data.get("status") ?? "open"),
  };
}

function GradingDialog({
  periodId,
  initial,
  nextSequence,
  onClose,
}: {
  periodId: string;
  initial: GradingPeriod | null;
  nextSequence: number;
  onClose: () => void;
}) {
  const { run, pending, error } = useAction();

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const body = gradingBody(new FormData(event.currentTarget));
    const result = await run(() =>
      initial
        ? bff("PUT", `institution/grading-periods/${initial.id}`, body)
        : bff("POST", `institution/periods/${periodId}/grading-periods`, body),
    );
    if (result.ok) onClose();
  }

  const err = (name: string) => optionalError(error?.fieldErrors[name]);
  return (
    <Dialog open onOpenChange={(value) => (value ? undefined : onClose())}>
      <DialogContent>
        <DialogTitle>{initial ? "Editar etapa" : "Nova etapa avaliativa"}</DialogTitle>
        <DialogDescription>
          As etapas ficam dentro do período e as regulares não se sobrepõem.
        </DialogDescription>
        <form onSubmit={onSubmit} noValidate className="grid gap-4 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <FormError error={error} title="Não foi possível salvar" />
          </div>
          <Field id="grading-name" label="Nome" hint="Ex.: 1º bimestre" {...err("name")}>
            {(control) => (
              <Input {...control} name="name" defaultValue={initial?.name ?? ""} maxLength={40} />
            )}
          </Field>
          <Field id="grading-seq" label="Ordem" {...err("sequence")}>
            {(control) => (
              <Input
                {...control}
                name="sequence"
                type="number"
                min={1}
                max={20}
                defaultValue={initial?.sequence ?? nextSequence}
              />
            )}
          </Field>
          <Field id="grading-start" label="Início" {...err("start_date")}>
            {(control) => (
              <Input
                {...control}
                name="start_date"
                type="date"
                defaultValue={initial?.start_date ?? ""}
              />
            )}
          </Field>
          <Field id="grading-end" label="Fim" {...err("end_date")}>
            {(control) => (
              <Input
                {...control}
                name="end_date"
                type="date"
                defaultValue={initial?.end_date ?? ""}
              />
            )}
          </Field>
          <Field id="grading-deadline" label="Prazo de lançamento" {...err("entry_deadline")}>
            {(control) => (
              <Input
                {...control}
                name="entry_deadline"
                type="date"
                defaultValue={initial?.entry_deadline ?? ""}
              />
            )}
          </Field>
          <Field id="grading-status" label="Situação" {...err("status")}>
            {(control) => (
              <Select {...control} name="status" defaultValue={initial?.status ?? "open"}>
                <option value="open">Aberta</option>
                <option value="closed">Fechada</option>
              </Select>
            )}
          </Field>
          <label className="flex items-center gap-2 text-sm sm:col-span-2">
            <input
              type="checkbox"
              name="is_final_assessment"
              defaultChecked={initial?.is_final_assessment ?? false}
              className="size-4"
            />
            Etapa de recuperação final ou exame
          </label>
          <div className="flex justify-end gap-2 sm:col-span-2">
            <Button variant="secondary" onClick={onClose}>
              Cancelar
            </Button>
            <Button type="submit" loading={pending}>
              Salvar etapa
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export interface GradingPeriodsProps {
  periodId: string;
  items: readonly GradingPeriod[];
  canManage: boolean;
}

/** Etapas avaliativas do período: bimestres, trimestres ou N1/N2 (RF-NUC-003). */
export function GradingPeriods({ periodId, items, canManage }: GradingPeriodsProps) {
  const [editing, setEditing] = useState<GradingPeriod | "new" | null>(null);
  const [removing, setRemoving] = useState<GradingPeriod | null>(null);
  const removal = useAction();
  const nextSequence = items.reduce((max, g) => Math.max(max, g.sequence), 0) + 1;

  async function remove() {
    if (!removing) return;
    const result = await removal.run(() =>
      bff("DELETE", `institution/grading-periods/${removing.id}`),
    );
    if (result.ok) setRemoving(null);
  }

  return (
    <section aria-labelledby="grading-title" className="flex flex-col gap-3">
      <div className="flex items-center justify-between gap-2">
        <h2 id="grading-title" className="text-base font-semibold">
          Etapas avaliativas
        </h2>
        {canManage ? (
          <Button variant="secondary" onClick={() => setEditing("new")}>
            <Plus aria-hidden="true" />
            Nova etapa
          </Button>
        ) : null}
      </div>
      {removal.error ? (
        <InlineAlert tone="danger" title="Não foi possível remover">
          {removal.error.detail}
        </InlineAlert>
      ) : null}
      {items.length === 0 ? (
        <p className="text-text-muted text-sm">Nenhuma etapa cadastrada.</p>
      ) : (
        <Table caption="Etapas avaliativas do período">
          <THead>
            <tr>
              <Th>Ordem</Th>
              <Th>Etapa</Th>
              <Th>Datas</Th>
              <Th>Prazo de lançamento</Th>
              <Th>Situação</Th>
              {canManage ? <Th className="text-right">Ações</Th> : null}
            </tr>
          </THead>
          <TBody>
            {items.map((g) => {
              const status = gradingStatus(g.status);
              return (
                <tr key={g.id}>
                  <Td>{g.sequence}</Td>
                  <Td>
                    {g.name}
                    {g.is_final_assessment ? (
                      <span className="text-text-muted block text-xs">Recuperação final/exame</span>
                    ) : null}
                  </Td>
                  <Td>
                    {formatDate(g.start_date)} a {formatDate(g.end_date)}
                  </Td>
                  <Td>{formatDate(g.entry_deadline)}</Td>
                  <Td>
                    <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
                  </Td>
                  {canManage ? (
                    <Td className="text-right">
                      <div className="flex justify-end gap-1">
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => setEditing(g)}
                          aria-label={`Editar ${g.name}`}
                        >
                          <Pencil aria-hidden="true" />
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() => setRemoving(g)}
                          aria-label={`Remover ${g.name}`}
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
        <GradingDialog
          periodId={periodId}
          initial={editing === "new" ? null : editing}
          nextSequence={nextSequence}
          onClose={() => setEditing(null)}
        />
      ) : null}
      <ConfirmDialog
        open={removing !== null}
        onOpenChange={(value) => (value ? undefined : setRemoving(null))}
        title={`Remover ${removing?.name ?? "etapa"}?`}
        consequence="A etapa é excluída do período. A remoção fica registrada na auditoria."
        confirmLabel="Remover etapa"
        destructive
        loading={removal.pending}
        onConfirm={remove}
      />
    </section>
  );
}
