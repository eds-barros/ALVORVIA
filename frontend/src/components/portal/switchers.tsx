"use client";

import { useRouter } from "next/navigation";
import { useId } from "react";

import { Select } from "@/components/ui/select";
import {
  institutionUrl,
  relationshipLabel,
  STUDENT_COOKIE,
  type PortalContext,
  type PortalStudent,
} from "@/lib/portal";

const ONE_YEAR = 60 * 60 * 24 * 365;

/** Seletor de aluno (HU-POR-001): só os alunos vinculados, vindos da API. */
export function StudentSwitcher({
  students,
  selectedId,
}: {
  students: readonly PortalStudent[];
  selectedId: string | null;
}) {
  const router = useRouter();
  const id = useId();
  if (students.length === 0) {
    return <p className="text-text-muted text-sm">Nenhum aluno vinculado a esta conta.</p>;
  }
  const current = students.find((s) => s.id === selectedId) ?? students[0]!;
  if (students.length === 1) {
    return (
      <p className="text-sm">
        <span className="font-medium">{current.name}</span>
        <span className="text-text-muted"> · {current.unit_name}</span>
      </p>
    );
  }
  return (
    <div className="flex items-center gap-2">
      <label htmlFor={id} className="text-text-muted text-sm">
        Aluno
      </label>
      <Select
        id={id}
        value={current.id}
        className="sm:w-72"
        onChange={(event) => {
          document.cookie = `${STUDENT_COOKIE}=${event.currentTarget.value}; Path=/portal; Max-Age=${ONE_YEAR}; SameSite=Lax`;
          router.refresh();
        }}
      >
        {students.map((s) => (
          <option key={s.id} value={s.id}>
            {s.name} ({relationshipLabel(s.relationship)})
          </option>
        ))}
      </Select>
    </div>
  );
}

/** Seletor de instituição: leva ao portal da outra instituição (cada uma tem sessão própria). */
export function InstitutionSwitcher({
  institutions,
}: {
  institutions: PortalContext["institutions"];
}) {
  const id = useId();
  if (institutions.length < 2) return null;
  const current = institutions.find((i) => i.current);
  return (
    <div className="flex items-center gap-2">
      <label htmlFor={id} className="text-text-muted text-sm">
        Instituição
      </label>
      <Select
        id={id}
        value={current?.domain ?? ""}
        className="sm:w-64"
        onChange={(event) => {
          const target = institutions.find((i) => i.domain === event.currentTarget.value);
          if (target && !target.current) {
            window.location.assign(institutionUrl(target.domain, new URL(window.location.href)));
          }
        }}
      >
        {institutions.map((i) => (
          <option key={i.domain} value={i.domain}>
            {i.name}
          </option>
        ))}
      </Select>
    </div>
  );
}
