"use client";

import { Plus, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, type FormEvent, type ReactNode } from "react";

import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { SchemeSimulator } from "@/components/academic/scheme-simulator";
import {
  FINAL_RECOVERIES,
  FORMULAS,
  formatGrade,
  RECOVERIES,
  ROUNDINGS,
  SCHEME_KINDS,
  type Scheme,
} from "@/lib/academic";
import type { components } from "@/lib/api/schema";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";

export type SavedScheme = components["schemas"]["Scheme"];
export type CurriculumOption = components["schemas"]["CurriculumOption"];

const LIST = "/app/academico/avaliacao";
const dot = (value: string) => value.trim().replace(",", ".");
const levelKey = (curriculum: string, level: string | null) => `${curriculum}:${level ?? ""}`;

function Group({ title, hint, children }: { title: string; hint?: string; children: ReactNode }) {
  return (
    <fieldset className="border-border bg-surface flex flex-col gap-4 rounded-md border p-4">
      <legend className="px-1 font-semibold">{title}</legend>
      {hint ? <p className="text-text-muted text-sm">{hint}</p> : null}
      {children}
    </fieldset>
  );
}

/** Regras de um sistema de avaliação, onde ele vale e um simulador (T-171, HU-ACA-002). */
export function SchemeForm({
  scheme,
  options,
}: {
  scheme?: SavedScheme;
  options: CurriculumOption[];
}) {
  const router = useRouter();
  const { run, pending, error } = useAction();
  const [form, setForm] = useState(() => ({
    name: scheme?.name ?? "",
    kind: scheme?.kind ?? ("numeric" as const),
    max_value: formatGrade(scheme?.max_value ?? "10"),
    decimal_places: scheme?.decimal_places ?? 1,
    rounding: scheme?.rounding ?? ("half_up" as const),
    passing_grade: formatGrade(scheme?.passing_grade ?? "6"),
    final_passing_grade: formatGrade(scheme?.final_passing_grade ?? "6"),
    stage_formula: scheme?.stage_formula ?? ("weighted" as const),
    final_formula: scheme?.final_formula ?? ("arithmetic" as const),
    recovery_policy: scheme?.recovery_policy ?? ("replace_if_higher" as const),
    final_recovery_policy: scheme?.final_recovery_policy ?? ("none" as const),
    final_recovery_passing_grade: formatGrade(scheme?.final_recovery_passing_grade ?? "6"),
    is_active: scheme?.is_active ?? true,
  }));
  const [weights, setWeights] = useState<string[]>(() => {
    const saved = [...(scheme?.weights ?? [])].sort((a, b) => a.sequence - b.sequence);
    const last = saved.at(-1)?.sequence ?? 4;
    return Array.from({ length: last }, (_, i) =>
      formatGrade(saved.find((w) => w.sequence === i + 1)?.weight ?? "1"),
    );
  });
  const [concepts, setConcepts] = useState(
    scheme?.concepts?.length
      ? scheme.concepts
      : [
          { code: "", label: "", is_passing: true },
          { code: "", label: "", is_passing: false },
        ],
  );
  const [assigned, setAssigned] = useState<ReadonlySet<string>>(
    () =>
      new Set(
        (scheme?.assignments ?? []).map((a) => levelKey(a.curriculum_id, a.level_id ?? null)),
      ),
  );
  const [removing, setRemoving] = useState(false);
  const locked = scheme?.is_used ?? false;
  const finalLocked = scheme?.is_final_locked ?? false;
  const numeric = form.kind === "numeric";
  const set = (change: Partial<typeof form>) => setForm((old) => ({ ...old, ...change }));
  const err = (name: string) => {
    const message = error?.fieldErrors[name];
    return message ? { error: message } : {};
  };

  const body: Scheme = {
    ...form,
    max_value: dot(form.max_value),
    passing_grade: dot(form.passing_grade),
    final_passing_grade: dot(form.final_passing_grade),
    final_recovery_passing_grade: dot(form.final_recovery_passing_grade),
    weights:
      form.final_formula === "weighted"
        ? weights.map((weight, i) => ({ sequence: i + 1, weight: dot(weight) }))
        : [],
    concepts: form.kind === "concept" ? concepts : [],
    assignments: [...assigned].map((key) => {
      const [curriculum_id, level_id] = key.split(":");
      return { curriculum_id: curriculum_id!, level_id: level_id || null };
    }),
  };

  async function submit(event: FormEvent) {
    event.preventDefault();
    const result = await run(
      () =>
        scheme
          ? bff("PUT", `academic/grading-schemes/${scheme.id}`, body)
          : bff("POST", "academic/grading-schemes", body),
      { refresh: false },
    );
    if (result.ok) router.push(LIST);
  }

  async function remove() {
    const result = await run(() => bff("DELETE", `academic/grading-schemes/${scheme!.id}`), {
      refresh: false,
    });
    if (result.ok) router.push(LIST);
    else setRemoving(false);
  }

  function toggle(key: string) {
    setAssigned((old) => {
      const next = new Set(old);
      if (!next.delete(key)) next.add(key);
      return next;
    });
  }

  const grade = (
    name: "max_value" | "passing_grade" | "final_passing_grade" | "final_recovery_passing_grade",
    label: string,
    disabled = locked,
  ) => (
    <Field id={`scheme-${name}`} label={label} {...err(name)}>
      {(c) => (
        <Input
          {...c}
          inputMode="decimal"
          value={form[name]}
          disabled={disabled}
          onChange={(e) => set({ [name]: e.target.value })}
        />
      )}
    </Field>
  );
  const choice = <
    K extends
      | "kind"
      | "rounding"
      | "stage_formula"
      | "final_formula"
      | "recovery_policy"
      | "final_recovery_policy",
  >(
    name: K,
    label: string,
    items: readonly { value: (typeof form)[K]; label: string }[],
    disabled = locked,
  ) => (
    <Field id={`scheme-${name}`} label={label} {...err(name)}>
      {(c) => (
        <Select
          {...c}
          value={form[name]}
          disabled={disabled}
          onChange={(e) => set({ [name]: e.target.value } as Partial<typeof form>)}
        >
          {items.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </Select>
      )}
    </Field>
  );

  return (
    <>
      <PageHeader
        title={scheme ? scheme.name : "Novo sistema de avaliação"}
        breadcrumbs={[
          { label: "Diários", href: "/app/academico" },
          { label: "Sistemas de avaliação", href: LIST },
          { label: scheme ? scheme.name : "Novo" },
        ]}
        actions={
          scheme && !locked ? (
            <Button variant="ghost" onClick={() => setRemoving(true)}>
              <Trash2 aria-hidden="true" />
              Excluir
            </Button>
          ) : null
        }
      />
      <form onSubmit={submit} noValidate className="flex max-w-4xl flex-col gap-6">
        {locked ? (
          <InlineAlert tone="info" title="Há diários fechados com este sistema">
            As regras de cálculo não mudam mais. Para mudá-las, crie outro sistema.
          </InlineAlert>
        ) : null}
        <Group title="Identificação">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field id="scheme-name" label="Nome" {...err("name")}>
              {(c) => (
                <Input
                  {...c}
                  value={form.name}
                  maxLength={80}
                  autoComplete="off"
                  onChange={(e) => set({ name: e.target.value })}
                />
              )}
            </Field>
            {choice("kind", "Tipo de avaliação", SCHEME_KINDS)}
          </div>
          <label className="flex min-h-11 items-center gap-2 text-sm">
            <input
              type="checkbox"
              className="size-4"
              checked={form.is_active}
              onChange={(e) => set({ is_active: e.target.checked })}
            />
            Ativo: os professores podem lançar com ele
          </label>
        </Group>

        {numeric ? (
          <>
            <Group title="Nota da etapa">
              <div className="grid gap-4 sm:grid-cols-2">
                {grade("max_value", "Nota máxima")}
                {grade("passing_grade", "Nota mínima da etapa")}
                {choice("stage_formula", "Como juntar as avaliações", FORMULAS)}
                {choice("recovery_policy", "Recuperação da etapa", RECOVERIES)}
                {choice("rounding", "Arredondamento", ROUNDINGS)}
                {form.rounding === "half_step" ? null : (
                  <Field id="scheme-places" label="Casas decimais">
                    {(c) => (
                      <Select
                        {...c}
                        value={form.decimal_places}
                        disabled={locked}
                        onChange={(e) => set({ decimal_places: Number(e.target.value) })}
                      >
                        {[0, 1, 2].map((n) => (
                          <option key={n} value={n}>
                            {n}
                          </option>
                        ))}
                      </Select>
                    )}
                  </Field>
                )}
              </div>
            </Group>
            <Group title="Nota do ano">
              <div className="grid gap-4 sm:grid-cols-2">
                {choice("final_formula", "Como juntar as etapas", FORMULAS)}
                {grade("final_passing_grade", "Nota mínima do ano")}
                {choice(
                  "final_recovery_policy",
                  "Recuperação final ou exame",
                  FINAL_RECOVERIES,
                  finalLocked,
                )}
                {form.final_recovery_policy === "none"
                  ? null
                  : grade(
                      "final_recovery_passing_grade",
                      "Nota mínima depois da recuperação final",
                      finalLocked,
                    )}
              </div>
              {form.final_recovery_policy === "none" ? null : (
                <p className="text-text-muted text-sm">
                  O período letivo precisa ter uma etapa marcada como recuperação final, em Períodos
                  letivos.
                </p>
              )}
              {form.final_formula === "weighted" ? (
                <div className="flex flex-wrap items-end gap-3">
                  {weights.map((value, i) => (
                    <Field
                      key={i}
                      id={`scheme-weight-${i}`}
                      label={`Peso da ${i + 1}ª`}
                      className="w-28"
                    >
                      {(c) => (
                        <Input
                          {...c}
                          inputMode="decimal"
                          value={value}
                          disabled={locked}
                          onChange={(e) =>
                            setWeights(weights.map((w, x) => (x === i ? e.target.value : w)))
                          }
                        />
                      )}
                    </Field>
                  ))}
                  {locked ? null : (
                    <>
                      <Button
                        variant="secondary"
                        disabled={weights.length >= 12}
                        onClick={() => setWeights([...weights, "1"])}
                      >
                        Mais uma etapa
                      </Button>
                      <Button
                        variant="ghost"
                        disabled={weights.length <= 1}
                        onClick={() => setWeights(weights.slice(0, -1))}
                      >
                        Tirar a última
                      </Button>
                    </>
                  )}
                </div>
              ) : null}
              {error?.fieldErrors.weights ? (
                <p className="text-danger text-sm font-medium">{error.fieldErrors.weights}</p>
              ) : null}
            </Group>
          </>
        ) : null}

        {form.kind === "concept" ? (
          <Group title="Escala de conceitos" hint="Do melhor para o pior.">
            <ul className="flex flex-col gap-3">
              {concepts.map((item, i) => {
                const change = (value: Partial<typeof item>) =>
                  setConcepts(concepts.map((c, x) => (x === i ? { ...c, ...value } : c)));
                return (
                  <li key={i} className="flex flex-wrap items-end gap-3">
                    <Field id={`concept-code-${i}`} label="Conceito" className="w-28">
                      {(c) => (
                        <Input
                          {...c}
                          value={item.code}
                          maxLength={10}
                          disabled={locked}
                          autoComplete="off"
                          onChange={(e) => change({ code: e.target.value })}
                        />
                      )}
                    </Field>
                    <Field
                      id={`concept-label-${i}`}
                      label="Significado"
                      optional
                      className="min-w-48 flex-1"
                    >
                      {(c) => (
                        <Input
                          {...c}
                          value={item.label}
                          maxLength={80}
                          disabled={locked}
                          autoComplete="off"
                          onChange={(e) => change({ label: e.target.value })}
                        />
                      )}
                    </Field>
                    <label className="flex h-10 items-center gap-2 text-sm">
                      <input
                        type="checkbox"
                        className="size-4"
                        checked={item.is_passing}
                        disabled={locked}
                        onChange={(e) => change({ is_passing: e.target.checked })}
                      />
                      Suficiente
                    </label>
                    {locked ? null : (
                      <Button
                        variant="ghost"
                        aria-label={`Remover o conceito ${item.code || i + 1}`}
                        disabled={concepts.length <= 2}
                        onClick={() => setConcepts(concepts.filter((_, x) => x !== i))}
                      >
                        <Trash2 aria-hidden="true" />
                      </Button>
                    )}
                  </li>
                );
              })}
            </ul>
            {error?.fieldErrors.concepts ? (
              <p className="text-danger text-sm font-medium">{error.fieldErrors.concepts}</p>
            ) : null}
            {locked ? null : (
              <Button
                variant="secondary"
                className="self-start"
                onClick={() =>
                  setConcepts([...concepts, { code: "", label: "", is_passing: false }])
                }
              >
                <Plus aria-hidden="true" />
                Conceito
              </Button>
            )}
          </Group>
        ) : null}

        <Group
          title="Onde vale"
          hint="A série marcada prevalece sobre a matriz inteira. Cada disciplina usa o sistema do seu tipo de avaliação."
        >
          {options.length === 0 ? (
            <p className="text-text-muted text-sm">Nenhuma matriz curricular publicada.</p>
          ) : (
            <ul className="divide-border divide-y">
              {options.map((c) => (
                <li key={c.id} className="py-3 first:pt-0 last:pb-0">
                  <p className="font-medium">{c.label}</p>
                  <div className="flex flex-wrap gap-x-5">
                    {[{ id: "", name: "Matriz inteira" }, ...c.levels].map((level) => {
                      const key = levelKey(c.id, level.id);
                      return (
                        <label key={key} className="flex min-h-11 items-center gap-2 text-sm">
                          <input
                            type="checkbox"
                            className="size-4"
                            checked={assigned.has(key)}
                            aria-label={`${c.label}: ${level.name}`}
                            onChange={() => toggle(key)}
                          />
                          {level.name}
                        </label>
                      );
                    })}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Group>

        {numeric ? <SchemeSimulator scheme={{ ...body, name: body.name || "Simulação" }} /> : null}

        {error && !removing ? (
          <InlineAlert tone="danger" title="Não foi possível salvar">
            {error.detail}
          </InlineAlert>
        ) : null}
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={() => router.push(LIST)}>
            Voltar
          </Button>
          <Button type="submit" loading={pending}>
            Salvar
          </Button>
        </div>
      </form>
      <ConfirmDialog
        open={removing}
        onOpenChange={setRemoving}
        title="Excluir o sistema de avaliação?"
        consequence="As séries que o usam ficam sem regra, e os professores não conseguem lançar até você escolher outro."
        confirmLabel="Excluir"
        destructive
        loading={pending}
        onConfirm={() => void remove()}
      />
    </>
  );
}
