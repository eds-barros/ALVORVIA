"use client";

import { Search, UserPlus } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import type { components } from "@/lib/api/schema";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { occupancyLabel } from "@/lib/enrollment";
import { queryString } from "@/lib/server/params";

type S = components["schemas"];
type ClassGroup = S["ClassGroupOccupancy"];
type StudentOption = S["StudentOption"];
type GuardianOption = S["GuardianOption"];

export interface PeriodChoice {
  id: string;
  name: string;
  unit_id: string;
}

export interface EnrollmentFormProps {
  units: { id: string; name: string }[];
  periods: PeriodChoice[];
  canOverride: boolean;
  /** Busca já preenchida, ao vir da campanha de rematrícula. */
  initialQuery?: string;
}

/** Nova matrícula (HU-MAT-002): aluno, turma com vagas e responsável financeiro. */
export function EnrollmentForm({
  units,
  periods,
  canOverride,
  initialQuery = "",
}: EnrollmentFormProps) {
  const router = useRouter();
  const { run, pending, error } = useAction();
  const [unitId, setUnitId] = useState(units[0]?.id ?? "");
  const unitPeriods = periods.filter((p) => p.unit_id === unitId);
  const [periodId, setPeriodId] = useState(unitPeriods[0]?.id ?? "");
  const [loaded, setLoaded] = useState<{ key: string; groups: ClassGroup[] }>({
    key: "",
    groups: [],
  });
  const groupsKey = unitId && periodId ? `${unitId}|${periodId}` : "";
  const groups: ClassGroup[] | null = !groupsKey
    ? []
    : loaded.key === groupsKey
      ? loaded.groups
      : null;
  const [groupId, setGroupId] = useState("");
  const [query, setQuery] = useState(initialQuery);
  const [students, setStudents] = useState<StudentOption[] | null>(null);
  const [student, setStudent] = useState<StudentOption | null>(null);
  const [guardians, setGuardians] = useState<GuardianOption[]>([]);
  const [guardianId, setGuardianId] = useState("");
  const [loadError, setLoadError] = useState("");

  useEffect(() => {
    if (!groupsKey) return;
    let alive = true;
    void bff<ClassGroup[]>(
      "GET",
      `enrollment/class-groups/${queryString({ unit_id: unitId, academic_period_id: periodId })}`,
    ).then((result) => {
      if (!alive) return;
      if (result.ok) {
        setLoaded({ key: groupsKey, groups: result.data });
        setLoadError("");
      } else {
        setLoaded({ key: groupsKey, groups: [] });
        setLoadError(result.error.detail);
      }
    });
    return () => {
      alive = false;
    };
  }, [unitId, periodId, groupsKey]);

  useEffect(() => {
    if (!student) return;
    let alive = true;
    void bff<GuardianOption[]>(
      "GET",
      `enrollment/students/${student.id}/guardians/${queryString({ academic_period_id: periodId })}`,
    ).then((result) => {
      if (!alive || !result.ok) return;
      setGuardians(result.data);
      setGuardianId(result.data.find((g) => g.is_default)?.person_id ?? "");
    });
    return () => {
      alive = false;
    };
  }, [student, periodId]);

  async function searchStudents() {
    const result = await bff<StudentOption[]>(
      "GET",
      `enrollment/students/${queryString({ q: query.trim() })}`,
    );
    if (result.ok) setStudents(result.data);
    else setLoadError(result.error.detail);
  }

  const group = (groups ?? []).find((g) => g.id === groupId);
  const full = group ? group.available === 0 : false;

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const result = await run<{ id: string }>(
      () =>
        bff("POST", "enrollment/enrollments", {
          student_id: student?.id ?? "",
          class_group_id: groupId,
          financial_guardian_id: guardianId,
          over_capacity_reason: String(form.get("over_capacity_reason") ?? ""),
          notes: String(form.get("notes") ?? ""),
        }),
      { refresh: false },
    );
    if (result.ok) router.push(`/app/matriculas/${result.data.id}`);
  }

  const fieldError = (name: string) => error?.fieldErrors[name];

  return (
    <form onSubmit={submit} className="flex flex-col gap-6" noValidate>
      {error ? (
        <InlineAlert tone="danger" title="Não foi possível registrar a matrícula">
          {error.detail}
        </InlineAlert>
      ) : null}
      {loadError ? (
        <InlineAlert tone="warning" title="Falha ao carregar dados">
          {loadError}
        </InlineAlert>
      ) : null}

      <fieldset className="flex flex-col gap-4">
        <legend className="text-text mb-2 font-semibold">1. Aluno</legend>
        <div className="flex flex-wrap items-end gap-2">
          <label className="flex flex-col gap-1 text-sm sm:w-80">
            <span className="font-medium">Buscar aluno</span>
            <Input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  void searchStudents();
                }
              }}
              placeholder="Nome ou RA"
            />
          </label>
          <Button type="button" variant="secondary" onClick={() => void searchStudents()}>
            <Search aria-hidden="true" />
            Buscar
          </Button>
        </div>
        {students !== null && students.length === 0 ? (
          <p className="text-text-muted text-sm">
            Nenhum aluno encontrado. Cadastre a pessoa como aluno em Pessoas.
          </p>
        ) : null}
        {students && students.length > 0 ? (
          <ul aria-label="Alunos encontrados" className="flex flex-col gap-2">
            {students.map((s) => (
              <li key={s.id}>
                <label className="border-border hover:bg-surface-muted flex cursor-pointer items-center gap-3 rounded-md border p-2 text-sm">
                  <input
                    type="radio"
                    name="student"
                    checked={student?.id === s.id}
                    onChange={() => setStudent(s)}
                  />
                  <span className="flex-1">
                    <span className="font-medium">{s.name}</span>
                    <span className="text-text-muted ml-2 font-mono text-xs">
                      RA {s.registration_number}
                    </span>
                  </span>
                  {s.is_complete ? null : (
                    <StatusBadge tone="warning">Cadastro incompleto</StatusBadge>
                  )}
                </label>
              </li>
            ))}
          </ul>
        ) : null}
        {fieldError("student_id") ? (
          <span className="text-danger text-xs" role="alert">
            {fieldError("student_id")}
          </span>
        ) : null}
      </fieldset>

      <fieldset className="flex flex-col gap-4">
        <legend className="text-text mb-2 font-semibold">2. Turma</legend>
        <div className="flex flex-wrap gap-4">
          <label className="flex flex-col gap-1 text-sm sm:w-64">
            <span className="font-medium">Unidade</span>
            <Select
              value={unitId}
              onChange={(e) => {
                setUnitId(e.target.value);
                setPeriodId(periods.find((p) => p.unit_id === e.target.value)?.id ?? "");
                setGroupId("");
              }}
            >
              {units.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.name}
                </option>
              ))}
            </Select>
          </label>
          <label className="flex flex-col gap-1 text-sm sm:w-64">
            <span className="font-medium">Período letivo</span>
            <Select
              value={periodId}
              onChange={(e) => {
                setPeriodId(e.target.value);
                setGroupId("");
              }}
            >
              {unitPeriods.length === 0 ? <option value="">Nenhum período aberto</option> : null}
              {unitPeriods.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </Select>
          </label>
        </div>
        {groups === null ? (
          <p className="text-text-muted text-sm" role="status">
            Carregando turmas…
          </p>
        ) : groups.length === 0 ? (
          <p className="text-text-muted text-sm">Nenhuma turma aberta neste período.</p>
        ) : (
          <ul aria-label="Turmas" className="grid gap-2 sm:grid-cols-2">
            {groups.map((g) => {
              const occ = occupancyLabel(g);
              return (
                <li key={g.id}>
                  <label className="border-border hover:bg-surface-muted flex cursor-pointer items-center gap-3 rounded-md border p-2 text-sm">
                    <input
                      type="radio"
                      name="class_group"
                      checked={groupId === g.id}
                      onChange={() => setGroupId(g.id)}
                    />
                    <span className="flex-1">
                      <span className="font-medium">{g.name}</span>
                      <span className="text-text-muted block text-xs">
                        {g.level_name} · {g.program_name}
                      </span>
                    </span>
                    <StatusBadge tone={occ.tone}>{occ.label}</StatusBadge>
                  </label>
                </li>
              );
            })}
          </ul>
        )}
        {full ? (
          canOverride ? (
            <Field
              id="over-capacity-reason"
              label="Justificativa da vaga excedente"
              hint="A turma está lotada. Sua permissão permite matricular acima da capacidade (RN-MAT-001)."
              error={fieldError("over_capacity_reason")}
              className="sm:max-w-xl"
            >
              {(control) => <Input {...control} name="over_capacity_reason" maxLength={1000} />}
            </Field>
          ) : (
            <InlineAlert tone="warning" title="Turma lotada">
              Escolha outra turma ou peça à Direção a matrícula acima da capacidade.
            </InlineAlert>
          )
        ) : null}
      </fieldset>

      <fieldset className="flex flex-col gap-4">
        <legend className="text-text mb-2 font-semibold">3. Responsável financeiro</legend>
        {!student ? (
          <p className="text-text-muted text-sm">Escolha o aluno para ver os responsáveis.</p>
        ) : guardians.length === 0 ? (
          <p className="text-text-muted text-sm">
            O aluno não tem responsável vinculado. Vincule um responsável no cadastro do aluno.
          </p>
        ) : (
          <label className="flex flex-col gap-1 text-sm sm:w-96">
            <span className="font-medium">Responsável financeiro</span>
            <Select
              value={guardianId}
              onChange={(e) => setGuardianId(e.target.value)}
              aria-invalid={fieldError("financial_guardian_id") ? true : undefined}
            >
              <option value="">Selecione</option>
              {guardians.map((g) => (
                <option key={g.person_id} value={g.person_id}>
                  {g.name} ({g.relationship})
                </option>
              ))}
            </Select>
            {fieldError("financial_guardian_id") ? (
              <span className="text-danger text-xs" role="alert">
                {fieldError("financial_guardian_id")}
              </span>
            ) : null}
          </label>
        )}
        <Field id="enrollment-notes" label="Observações" hint="Opcional." className="sm:max-w-xl">
          {(control) => <Input {...control} name="notes" maxLength={1000} />}
        </Field>
      </fieldset>

      <div>
        <Button
          type="submit"
          loading={pending}
          disabled={!student || !groupId || !guardianId || (full && !canOverride)}
        >
          <UserPlus aria-hidden="true" />
          Registrar matrícula
        </Button>
        <p className="text-text-muted mt-2 text-xs">
          A matrícula fica pendente, com a vaga reservada, até ser efetivada.
        </p>
      </div>
    </form>
  );
}
