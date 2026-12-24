"use client";

import { FileText, Pencil, Plus, Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";

import { PageHeader } from "@/components/layout/page-header";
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
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import { formatHours, formatPct, type Transcript } from "@/lib/academic";
import type { components } from "@/lib/api/schema";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { formatDateTime } from "@/lib/format";
import { browserDownloadUrl } from "@/lib/people";

type Year = Transcript["years"][number];
interface SubjectRow {
  name: string;
  grade: string;
  hours: string;
}

const dot = (value: string) => value.trim().replace(",", ".");
const show = (value: string | null | undefined) =>
  value === null || value === undefined ? "" : formatHours(value).replace(/\./g, "");

/** Ano cursado em outra escola, como consta no histórico recebido. */
function PriorStudyDialog({
  studentId,
  year,
  onClose,
  onSaved,
}: {
  studentId: string;
  year: Year | null;
  onClose: () => void;
  onSaved: (data: Transcript) => void;
}) {
  const { run, pending, error } = useAction();
  const [city, state] = (year?.place ?? "/").split("/");
  const [rows, setRows] = useState<SubjectRow[]>(() =>
    year?.subjects.length
      ? year.subjects.map((s) => ({ name: s.name, grade: s.grade ?? "", hours: show(s.hours) }))
      : [{ name: "", grade: "", hours: "" }],
  );
  const err = (name: string) => {
    const message = error?.fieldErrors[name];
    return message ? { error: message } : {};
  };
  const change = (index: number, value: Partial<SubjectRow>) =>
    setRows(rows.map((r, i) => (i === index ? { ...r, ...value } : r)));

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const text = (name: string) => String(form.get(name) ?? "").trim();
    const body = {
      year: Number(text("year")),
      level_name: text("level_name"),
      school_name: text("school_name"),
      city: text("city"),
      state: text("state"),
      outcome: text("outcome"),
      total_hours: dot(text("total_hours")) || null,
      attendance_pct: dot(text("attendance_pct")) || null,
      subjects: rows
        .filter((r) => r.name.trim() || r.grade.trim() || r.hours.trim())
        .map((r) => ({ name: r.name.trim(), grade: r.grade.trim(), hours: dot(r.hours) || null })),
    };
    const result = await run(
      () =>
        year
          ? bff<Transcript>("PUT", `academic/prior-studies/${year.prior_id}`, body)
          : bff<Transcript>("POST", `academic/students/${studentId}/prior-studies`, body),
      { refresh: false },
    );
    if (result.ok) onSaved(result.data);
  }

  const input = (
    name: string,
    label: string,
    value: string,
    extra: { optional?: boolean; numeric?: boolean; max?: number } = {},
  ) => (
    <Field id={`prior-${name}`} label={label} optional={extra.optional ?? false} {...err(name)}>
      {(c) => (
        <Input
          {...c}
          name={name}
          defaultValue={value}
          autoComplete="off"
          {...(extra.numeric ? { inputMode: "decimal" as const } : {})}
          {...(extra.max ? { maxLength: extra.max } : {})}
        />
      )}
    </Field>
  );

  return (
    <Dialog open onOpenChange={(open) => (open ? undefined : onClose())}>
      <DialogContent className="max-h-[calc(100dvh-2rem)] max-w-2xl overflow-y-auto">
        <DialogTitle>{year ? "Editar ano de outra escola" : "Ano de outra escola"}</DialogTitle>
        <DialogDescription>
          Copie os dados do histórico emitido pela escola de origem.
        </DialogDescription>
        <form onSubmit={submit} noValidate className="flex flex-col gap-4">
          <div className="grid gap-4 sm:grid-cols-2">
            {input("year", "Ano letivo", year ? String(year.year) : "", { numeric: true, max: 4 })}
            {input("level_name", "Série ou ano", year?.level_name ?? "", { max: 60 })}
            {input("school_name", "Escola", year?.school_name ?? "", { max: 150 })}
            {input("outcome", "Resultado", year?.outcome ?? "", { max: 60 })}
            {input("city", "Cidade", city ?? "", { max: 100 })}
            {input("state", "UF", state ?? "", { max: 2 })}
            {input("total_hours", "Carga horária do ano", show(year?.total_hours), {
              optional: true,
              numeric: true,
            })}
            {input("attendance_pct", "Frequência (%)", show(year?.attendance_pct), {
              optional: true,
              numeric: true,
            })}
          </div>
          <fieldset className="flex flex-col gap-3">
            <legend className="mb-2 font-semibold">Disciplinas</legend>
            {rows.map((r, i) => (
              <div
                key={i}
                className="grid grid-cols-[1fr_1fr_auto] items-end gap-2 sm:grid-cols-[1fr_6rem_7rem_auto]"
              >
                <Input
                  className="col-span-3 sm:col-span-1"
                  aria-label={`Disciplina ${i + 1}`}
                  placeholder="Disciplina"
                  maxLength={150}
                  value={r.name}
                  onChange={(e) => change(i, { name: e.target.value })}
                />
                <Input
                  aria-label={`Nota ou conceito da disciplina ${i + 1}`}
                  placeholder="Nota"
                  maxLength={20}
                  value={r.grade}
                  onChange={(e) => change(i, { grade: e.target.value })}
                />
                <Input
                  aria-label={`Carga horária da disciplina ${i + 1}`}
                  placeholder="Horas"
                  inputMode="decimal"
                  value={r.hours}
                  onChange={(e) => change(i, { hours: e.target.value })}
                />
                <Button
                  variant="ghost"
                  aria-label={`Remover a disciplina ${i + 1}`}
                  disabled={rows.length === 1}
                  onClick={() => setRows(rows.filter((_, x) => x !== i))}
                >
                  <Trash2 aria-hidden="true" />
                </Button>
              </div>
            ))}
            <Button
              variant="secondary"
              className="self-start"
              onClick={() => setRows([...rows, { name: "", grade: "", hours: "" }])}
            >
              <Plus aria-hidden="true" />
              Disciplina
            </Button>
          </fieldset>
          {error ? (
            <InlineAlert tone="danger" title="Não foi possível salvar">
              {error.detail}
            </InlineAlert>
          ) : null}
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={onClose}>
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

/** Histórico escolar: anos daqui, anos de outras escolas e emissão (RF-ACA-010). */
export function TranscriptScreen({ initial }: { initial: Transcript }) {
  const { run, pending, error } = useAction();
  const [data, setData] = useState(initial);
  const [editing, setEditing] = useState<Year | "new" | null>(null);
  const [removing, setRemoving] = useState<Year | null>(null);
  const path = `academic/students/${data.student_id}/transcript`;

  async function reload() {
    const fresh = await run(() => bff<Transcript>("GET", path), { refresh: false });
    if (fresh.ok) setData(fresh.data);
  }

  async function issue() {
    const result = await run(() => bff<components["schemas"]["AcademicDownload"]>("POST", path), {
      refresh: false,
    });
    if (!result.ok) return;
    window.open(browserDownloadUrl(result.data.url), "_blank", "noopener");
    await reload();
  }

  async function remove() {
    const result = await run(() => bff("DELETE", `academic/prior-studies/${removing!.prior_id}`), {
      refresh: false,
    });
    setRemoving(null);
    if (result.ok) await reload();
  }

  return (
    <>
      <PageHeader
        title="Histórico escolar"
        description={`${data.student_name} · RA ${data.registration_number}`}
        breadcrumbs={[
          { label: "Resultado final", href: "/app/academico/resultados" },
          { label: "Histórico escolar" },
        ]}
        actions={
          <>
            <Button variant="secondary" onClick={() => setEditing("new")}>
              <Plus aria-hidden="true" />
              Ano de outra escola
            </Button>
            <Button
              disabled={!data.years.some((y) => y.is_final)}
              loading={pending && !removing}
              onClick={() => void issue()}
            >
              <FileText aria-hidden="true" />
              Emitir histórico
            </Button>
          </>
        }
      />
      <div className="flex flex-col gap-5">
        <p className="text-text-muted text-sm">
          {data.issued_at
            ? `Última emissão em ${formatDateTime(data.issued_at)} · ${data.issues_total} emissão(ões). Cada uma fica guardada nos documentos.`
            : "Ainda não emitido. Só entram os anos com resultado publicado e os de outras escolas."}
        </p>
        {error && !editing ? (
          <InlineAlert tone="danger" title="Não foi possível concluir">
            {error.detail}
          </InlineAlert>
        ) : null}
        {data.years.length === 0 ? null : (
          <Table caption="Anos do histórico">
            <THead>
              <tr>
                <Th>Ano e série</Th>
                <Th>Escola</Th>
                <Th>Resultado</Th>
                <Th>Carga e frequência</Th>
                <Th>Disciplinas</Th>
                <Th>Ações</Th>
              </tr>
            </THead>
            <TBody>
              {data.years.map((y) => (
                <tr key={`${y.year}-${y.level_name}-${y.prior_id ?? "own"}`}>
                  <Td>
                    <span className="font-medium">{y.year}</span>
                    <span className="block">{y.level_name}</span>
                  </Td>
                  <Td>
                    {y.school_name}
                    <span className="text-text-muted block text-xs">
                      {y.prior_id ? y.place : "Nesta instituição"}
                    </span>
                  </Td>
                  <Td>
                    {y.is_final ? y.outcome : <StatusBadge tone="neutral">{y.outcome}</StatusBadge>}
                  </Td>
                  <Td>
                    {y.total_hours === null ? "—" : `${formatHours(y.total_hours)} h`}
                    <span className="text-text-muted block text-xs">
                      Frequência {formatPct(y.attendance_pct)}
                    </span>
                  </Td>
                  <Td>
                    {y.subjects.length === 0
                      ? "—"
                      : y.subjects.map((s) => `${s.name}: ${s.grade || "—"}`).join("; ")}
                  </Td>
                  <Td>
                    {y.prior_id ? (
                      <span className="flex gap-1">
                        <Button
                          variant="ghost"
                          size="sm"
                          aria-label={`Editar ${y.year}, ${y.level_name}`}
                          onClick={() => setEditing(y)}
                        >
                          <Pencil aria-hidden="true" />
                        </Button>
                        <Button
                          variant="ghost"
                          size="sm"
                          aria-label={`Excluir ${y.year}, ${y.level_name}`}
                          onClick={() => setRemoving(y)}
                        >
                          <Trash2 aria-hidden="true" />
                        </Button>
                      </span>
                    ) : (
                      "—"
                    )}
                  </Td>
                </tr>
              ))}
            </TBody>
          </Table>
        )}
      </div>
      {editing ? (
        <PriorStudyDialog
          studentId={data.student_id}
          year={editing === "new" ? null : editing}
          onClose={() => setEditing(null)}
          onSaved={(next) => {
            setData(next);
            setEditing(null);
          }}
        />
      ) : null}
      <ConfirmDialog
        open={removing !== null}
        onOpenChange={() => setRemoving(null)}
        title="Excluir este ano do histórico?"
        consequence="Os históricos já emitidos continuam guardados. A exclusão fica na auditoria."
        confirmLabel="Excluir"
        destructive
        loading={pending}
        onConfirm={() => void remove()}
      />
    </>
  );
}
