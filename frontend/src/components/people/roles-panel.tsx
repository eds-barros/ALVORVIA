"use client";

import { Plus, Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import type { components } from "@/lib/api/schema";
import { bff, type BffError } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { DEGREES, labelOf, REGIMES } from "@/lib/people";

type Teacher = components["schemas"]["Teacher"];
type Staff = components["schemas"]["Staff"];
type UnitOption = components["schemas"]["UnitOption"];

interface QualificationRow {
  degree: string;
  course_name: string;
  institution_name: string;
  completion_year: string;
}

function Errors({ error }: { error: BffError | null }) {
  if (!error) return null;
  const fields = Object.values(error.fieldErrors);
  return (
    <InlineAlert tone="danger" title="Não foi possível salvar">
      {fields.length ? fields.join(" · ") : error.detail}
    </InlineAlert>
  );
}

/** Papel de professor: titulação, regime e formação (RF-CAD-009). */
export function TeacherForm({
  personId,
  teacher,
  canManage,
}: {
  personId: string;
  teacher: Teacher | null;
  canManage: boolean;
}) {
  const { run, pending, error } = useAction();
  const [rows, setRows] = useState<QualificationRow[]>(
    (teacher?.qualifications ?? []).map((q) => ({
      degree: q.degree,
      course_name: q.course_name,
      institution_name: q.institution_name,
      completion_year: q.completion_year ? String(q.completion_year) : "",
    })),
  );

  if (!canManage) {
    return teacher ? (
      <dl className="grid gap-3 text-sm sm:grid-cols-3">
        <div>
          <dt className="text-text-muted">Maior titulação</dt>
          <dd>{labelOf(DEGREES, teacher.highest_degree)}</dd>
        </div>
        <div>
          <dt className="text-text-muted">Regime</dt>
          <dd>{labelOf(REGIMES, teacher.regime)}</dd>
        </div>
        <div>
          <dt className="text-text-muted">Carga semanal</dt>
          <dd>{teacher.contracted_weekly_hours ? `${teacher.contracted_weekly_hours} h` : "—"}</dd>
        </div>
      </dl>
    ) : (
      <p className="text-text-muted text-sm">Esta pessoa não é professor.</p>
    );
  }

  const update = (i: number, patch: Partial<QualificationRow>) =>
    setRows((r) => r.map((row, j) => (j === i ? { ...row, ...patch } : row)));

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const body = {
      highest_degree: String(data.get("highest_degree") ?? "bachelor"),
      regime: String(data.get("regime") ?? "hourly"),
      contracted_weekly_hours: String(data.get("contracted_weekly_hours") ?? "") || null,
      lattes_url: String(data.get("lattes_url") ?? "").trim(),
      is_active: data.get("is_active") === "on",
      qualifications: rows.map((q) => ({
        degree: q.degree,
        course_name: q.course_name.trim(),
        institution_name: q.institution_name.trim(),
        completion_year: q.completion_year ? Number(q.completion_year) : null,
      })),
    };
    await run(() =>
      teacher
        ? bff("PUT", `people/teachers/${teacher.id}`, body)
        : bff("POST", `people/${personId}/teacher`, body),
    );
  }

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
      <Errors error={error} />
      <div className="grid gap-3 sm:grid-cols-3">
        <label className="flex flex-col gap-1 text-sm">
          <span className="font-medium">Maior titulação</span>
          <Select name="highest_degree" defaultValue={teacher?.highest_degree ?? "bachelor"}>
            {DEGREES.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </Select>
        </label>
        <label className="flex flex-col gap-1 text-sm">
          <span className="font-medium">Regime</span>
          <Select name="regime" defaultValue={teacher?.regime ?? "hourly"}>
            {REGIMES.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </Select>
        </label>
        <label className="flex flex-col gap-1 text-sm">
          <span className="font-medium">Carga semanal em horas (opcional)</span>
          <Input
            name="contracted_weekly_hours"
            inputMode="decimal"
            defaultValue={teacher?.contracted_weekly_hours ?? ""}
          />
        </label>
        <label className="flex flex-col gap-1 text-sm sm:col-span-2">
          <span className="font-medium">Currículo Lattes (opcional)</span>
          <Input name="lattes_url" type="url" defaultValue={teacher?.lattes_url ?? ""} />
        </label>
        <label className="flex items-center gap-2 self-end text-sm">
          <input
            type="checkbox"
            name="is_active"
            defaultChecked={teacher?.is_active ?? true}
            className="size-4"
          />
          Em atividade
        </label>
      </div>
      <fieldset className="border-border flex flex-col gap-2 rounded-md border p-3">
        <legend className="px-1 text-sm font-medium">Formação</legend>
        {rows.map((row, i) => (
          <div key={i} className="grid items-center gap-2 sm:grid-cols-[12rem_1fr_1fr_7rem_auto]">
            <Select
              aria-label={`Nível da formação ${i + 1}`}
              value={row.degree}
              onChange={(e) => update(i, { degree: e.target.value })}
            >
              {DEGREES.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </Select>
            <Input
              aria-label={`Curso da formação ${i + 1}`}
              placeholder="Curso"
              value={row.course_name}
              onChange={(e) => update(i, { course_name: e.target.value })}
            />
            <Input
              aria-label={`Instituição da formação ${i + 1}`}
              placeholder="Instituição"
              value={row.institution_name}
              onChange={(e) => update(i, { institution_name: e.target.value })}
            />
            <Input
              aria-label={`Ano de conclusão da formação ${i + 1}`}
              placeholder="Ano"
              inputMode="numeric"
              value={row.completion_year}
              onChange={(e) => update(i, { completion_year: e.target.value })}
            />
            <Button
              type="button"
              variant="ghost"
              aria-label={`Remover formação ${i + 1}`}
              onClick={() => setRows((r) => r.filter((_, j) => j !== i))}
            >
              <Trash2 aria-hidden="true" />
            </Button>
          </div>
        ))}
        <div>
          <Button
            type="button"
            variant="secondary"
            onClick={() =>
              setRows((r) => [
                ...r,
                { degree: "bachelor", course_name: "", institution_name: "", completion_year: "" },
              ])
            }
          >
            <Plus aria-hidden="true" />
            Adicionar formação
          </Button>
        </div>
      </fieldset>
      <div>
        <Button type="submit" loading={pending}>
          {teacher ? "Salvar dados do professor" : "Cadastrar como professor"}
        </Button>
      </div>
    </form>
  );
}

/** Papel de funcionário: cargo, setor e lotação (RF-CAD-010). */
export function StaffForm({
  personId,
  staff,
  units,
  canManage,
}: {
  personId: string;
  staff: Staff | null;
  units: UnitOption[];
  canManage: boolean;
}) {
  const { run, pending, error } = useAction();

  if (!canManage) {
    return staff ? (
      <p className="text-sm">
        {staff.job_title}
        {staff.department ? ` · ${staff.department}` : ""} ·{" "}
        {units.find((u) => u.id === staff.unit_id)?.name ?? "outra unidade"}
      </p>
    ) : (
      <p className="text-text-muted text-sm">Esta pessoa não é funcionário.</p>
    );
  }

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const body = {
      unit_id: String(data.get("unit_id") ?? ""),
      job_title: String(data.get("job_title") ?? "").trim(),
      department: String(data.get("department") ?? "").trim(),
      hired_on: String(data.get("hired_on") ?? "") || null,
      is_active: data.get("is_active") === "on",
    };
    await run(() =>
      staff
        ? bff("PUT", `people/staff/${staff.id}`, body)
        : bff("POST", `people/${personId}/staff`, body),
    );
  }

  return (
    <form onSubmit={onSubmit} noValidate className="grid gap-3 sm:grid-cols-2">
      <div className="sm:col-span-2">
        <Errors error={error} />
      </div>
      <label className="flex flex-col gap-1 text-sm">
        <span className="font-medium">Cargo</span>
        <Input name="job_title" defaultValue={staff?.job_title ?? ""} maxLength={100} />
      </label>
      <label className="flex flex-col gap-1 text-sm">
        <span className="font-medium">Setor (opcional)</span>
        <Input name="department" defaultValue={staff?.department ?? ""} maxLength={100} />
      </label>
      <label className="flex flex-col gap-1 text-sm">
        <span className="font-medium">Unidade de lotação</span>
        <Select name="unit_id" defaultValue={staff?.unit_id ?? units[0]?.id ?? ""}>
          {units.map((u) => (
            <option key={u.id} value={u.id}>
              {u.name}
            </option>
          ))}
        </Select>
      </label>
      <label className="flex flex-col gap-1 text-sm">
        <span className="font-medium">Admissão (opcional)</span>
        <Input name="hired_on" type="date" defaultValue={staff?.hired_on ?? ""} />
      </label>
      <label className="flex items-center gap-2 text-sm">
        <input
          type="checkbox"
          name="is_active"
          defaultChecked={staff?.is_active ?? true}
          className="size-4"
        />
        Em atividade
      </label>
      <div className="sm:col-span-2">
        <Button type="submit" loading={pending} disabled={units.length === 0}>
          {staff ? "Salvar dados do funcionário" : "Cadastrar como funcionário"}
        </Button>
      </div>
    </form>
  );
}
