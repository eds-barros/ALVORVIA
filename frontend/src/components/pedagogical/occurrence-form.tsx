"use client";

import { Pencil, Plus, Search } from "lucide-react";
import { useState, type FormEvent } from "react";

import { TEXTAREA } from "@/components/curriculum/catalog";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import {
  severityLabel,
  type OccurrenceDetail,
  type OccurrenceStudent,
  type OccurrenceType,
} from "@/lib/occurrences";
import { queryString } from "@/lib/server/params";

/** Escolha do aluno: a gestão busca por nome ou RA; o professor pode listar todos os seus. */
function StudentPicker({
  selected,
  onSelect,
  canManage,
  error,
}: {
  selected: string;
  onSelect: (id: string) => void;
  canManage: boolean;
  error?: string | undefined;
}) {
  const { run, pending, error: failure } = useAction();
  const [query, setQuery] = useState("");
  const [found, setFound] = useState<OccurrenceStudent[] | null>(null);

  async function search() {
    const result = await run<OccurrenceStudent[]>(
      () => bff("GET", `pedagogical/students/${queryString({ q: query.trim() })}`),
      { refresh: false },
    );
    if (!result.ok) return;
    setFound(result.data);
    onSelect(result.data.length === 1 ? result.data[0]!.id : "");
  }

  return (
    <fieldset className="flex flex-col gap-2">
      <legend className="sr-only">Aluno</legend>
      <Field
        id="occurrence-student"
        label="Aluno"
        hint={
          canManage ? "Nome ou RA." : "Nome ou RA. Busque em branco para ver todos os seus alunos."
        }
        {...(error ? { error } : {})}
      >
        {(c) => (
          <div className="flex gap-2">
            <Input
              {...c}
              value={query}
              maxLength={120}
              autoComplete="off"
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => {
                if (e.key !== "Enter") return;
                e.preventDefault();
                void search();
              }}
            />
            <Button variant="secondary" loading={pending} onClick={() => void search()}>
              <Search aria-hidden="true" />
              Buscar
            </Button>
          </div>
        )}
      </Field>
      {failure ? (
        <p role="alert" className="text-danger text-sm">
          {failure.detail}
        </p>
      ) : null}
      {found?.length === 0 ? (
        <p role="status" className="text-text-muted text-sm">
          Nenhum aluno encontrado. Escreva o nome ou o RA.
        </p>
      ) : null}
      {found && found.length > 0 ? (
        <ul
          aria-label="Alunos encontrados"
          className="border-border max-h-48 overflow-y-auto rounded-md border"
        >
          {found.map((s) => (
            <li key={s.id} className="border-border not-last:border-b">
              <label className="hover:bg-surface-muted flex min-h-11 cursor-pointer items-center gap-3 px-3 py-2 text-sm">
                <input
                  type="radio"
                  name="student"
                  checked={selected === s.id}
                  onChange={() => onSelect(s.id)}
                />
                <span>
                  <span className="font-medium">{s.name}</span>
                  <span className="text-text-muted block text-xs">
                    RA {s.registration_number}
                    {s.class_group_name ? `, ${s.class_group_name}` : ""}
                  </span>
                </span>
              </label>
            </li>
          ))}
        </ul>
      ) : null}
    </fieldset>
  );
}

/** Registra uma ocorrência ou corrige um relato ainda em análise. */
export function OccurrenceDialog({
  types,
  today,
  item,
  canManage = false,
}: {
  types: OccurrenceType[];
  today: string;
  item?: OccurrenceDetail;
  canManage?: boolean;
}) {
  const { run, pending, error, setError } = useAction();
  const [open, setOpen] = useState(false);
  const [student, setStudent] = useState("");
  const options = types.filter((t) => t.is_active || t.id === item?.type_id);
  const err = (name: string) => {
    const message = error?.fieldErrors[name];
    return message ? { error: message } : {};
  };

  function toggle(value: boolean) {
    setOpen(value);
    setStudent("");
    setError(null);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!item && !student) {
      const message = "Busque e escolha o aluno.";
      setError({
        status: 422,
        code: "validation_error",
        detail: message,
        fieldErrors: { student_id: message },
        retryAfterSeconds: null,
      });
      return;
    }
    const form = new FormData(event.currentTarget);
    const text = (name: string) => String(form.get(name) ?? "").trim();
    const body = {
      type_id: text("type"),
      occurred_on: text("date"),
      occurred_at_time: text("time") || null,
      description: text("description"),
    };
    const result = await run(() =>
      item
        ? bff("PUT", `pedagogical/occurrences/${item.id}`, body)
        : bff("POST", "pedagogical/occurrences", { ...body, student_id: student }),
    );
    if (result.ok) toggle(false);
  }

  return (
    <Dialog open={open} onOpenChange={toggle}>
      {item ? (
        <Button variant="secondary" onClick={() => toggle(true)}>
          <Pencil aria-hidden="true" />
          Corrigir relato
        </Button>
      ) : (
        <Button onClick={() => toggle(true)}>
          <Plus aria-hidden="true" />
          Registrar ocorrência
        </Button>
      )}
      <DialogContent className="max-w-2xl">
        <DialogTitle>{item ? "Corrigir relato" : "Registrar ocorrência"}</DialogTitle>
        <DialogDescription>
          O relato é interno. A família só recebe o texto que a Direção ou a Orientação escrever.
        </DialogDescription>
        {options.length === 0 ? (
          <InlineAlert tone="info" title="Nenhum tipo de ocorrência cadastrado">
            A Direção ou a Orientação cadastra os tipos em Ocorrências, no botão Tipos.
          </InlineAlert>
        ) : null}
        <form onSubmit={submit} noValidate className="flex flex-col gap-4">
          {error ? (
            <InlineAlert tone="danger" title="A ocorrência não foi salva">
              {error.detail}
            </InlineAlert>
          ) : null}
          {item ? null : (
            <StudentPicker
              selected={student}
              onSelect={setStudent}
              canManage={canManage}
              error={error?.fieldErrors["student_id"]}
            />
          )}
          <Field id="occurrence-type" label="Tipo" {...err("type_id")}>
            {(c) => (
              <Select {...c} name="type" defaultValue={item?.type_id ?? ""}>
                <option value="">Selecione</option>
                {options.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name} ({severityLabel(t.severity).toLowerCase()})
                  </option>
                ))}
              </Select>
            )}
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field id="occurrence-date" label="Data" {...err("occurred_on")}>
              {(c) => (
                <Input
                  {...c}
                  type="date"
                  name="date"
                  max={today}
                  defaultValue={item?.occurred_on ?? today}
                />
              )}
            </Field>
            <Field id="occurrence-time" label="Horário" optional {...err("occurred_at_time")}>
              {(c) => (
                <Input
                  {...c}
                  type="time"
                  name="time"
                  defaultValue={item?.occurred_at_time?.slice(0, 5) ?? ""}
                />
              )}
            </Field>
          </div>
          <Field
            id="occurrence-description"
            label="O que aconteceu"
            hint="Conte os fatos, sem opinião nem diagnóstico."
            {...err("description")}
          >
            {(c) => (
              <textarea
                {...c}
                name="description"
                rows={5}
                maxLength={4000}
                defaultValue={item?.description}
                className={TEXTAREA}
              />
            )}
          </Field>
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
