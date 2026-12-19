"use client";

import { Plus, Search, Trash2 } from "lucide-react";
import Link from "next/link";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import {
  ConfirmDialog,
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { formatDate } from "@/lib/format";
import { APPLIES_TO, labelOf, pendingLabel, RELATIONSHIPS, STUDENT_STATUS } from "@/lib/people";

type Student = components["schemas"]["Student"];
type Guardianship = components["schemas"]["Guardianship"];
type Pickup = components["schemas"]["Pickup"];
type Accommodation = components["schemas"]["Accommodation"];
type PersonListItem = components["schemas"]["PersonList"];
type UnitOption = components["schemas"]["UnitOption"];

export interface StudentPanelProps {
  personId: string;
  isMinor: boolean;
  student: Student | null;
  guardians: Guardianship[];
  pickups: Pickup[];
  accommodations: Accommodation[] | null;
  units: UnitOption[];
  canManage: boolean;
  canManageAccommodations: boolean;
}

function FieldErrors({
  error,
}: {
  error: { detail: string; fieldErrors: Record<string, string> } | null;
}) {
  if (!error) return null;
  const messages = Object.values(error.fieldErrors);
  return (
    <InlineAlert tone="danger" title="Não foi possível concluir">
      {messages.length ? messages.join(" · ") : error.detail}
    </InlineAlert>
  );
}

function StudentForm({
  personId,
  student,
  units,
}: Pick<StudentPanelProps, "personId" | "student" | "units">) {
  const { run, pending, error } = useAction();

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const body = {
      unit_id: String(data.get("unit_id") ?? ""),
      status: String(data.get("status") ?? "prospect"),
      previous_school: String(data.get("previous_school") ?? "").trim(),
      inep_student_code: String(data.get("inep_student_code") ?? "").trim(),
    };
    await run(() =>
      student
        ? bff("PUT", `people/students/${student.id}`, body)
        : bff("POST", `people/${personId}/student`, body),
    );
  }

  return (
    <form onSubmit={onSubmit} noValidate className="grid gap-3 sm:grid-cols-2">
      <div className="sm:col-span-2">
        <FieldErrors error={error} />
      </div>
      <label className="flex flex-col gap-1 text-sm">
        <span className="font-medium">Unidade</span>
        <Select name="unit_id" defaultValue={student?.unit_id ?? units[0]?.id ?? ""}>
          {units.map((u) => (
            <option key={u.id} value={u.id}>
              {u.name}
            </option>
          ))}
        </Select>
      </label>
      <label className="flex flex-col gap-1 text-sm">
        <span className="font-medium">Situação</span>
        <Select name="status" defaultValue={student?.status ?? "prospect"}>
          {STUDENT_STATUS.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </Select>
      </label>
      <label className="flex flex-col gap-1 text-sm">
        <span className="font-medium">Escola anterior (opcional)</span>
        <Input
          name="previous_school"
          defaultValue={student?.previous_school ?? ""}
          maxLength={200}
        />
      </label>
      <label className="flex flex-col gap-1 text-sm">
        <span className="font-medium">ID no Educacenso (opcional)</span>
        <Input
          name="inep_student_code"
          defaultValue={student?.inep_student_code ?? ""}
          inputMode="numeric"
          maxLength={12}
        />
      </label>
      <div className="sm:col-span-2">
        <Button type="submit" loading={pending} disabled={units.length === 0}>
          {student ? "Salvar dados do aluno" : "Cadastrar como aluno"}
        </Button>
      </div>
    </form>
  );
}

function AddGuardianDialog({ studentId }: { studentId: string }) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<PersonListItem[]>([]);
  const [selected, setSelected] = useState<PersonListItem | null>(null);
  const { run, pending, error } = useAction();

  async function search() {
    const result = await bff<PersonListItem[]>("GET", `people?q=${encodeURIComponent(query)}`);
    if (result.ok) setResults(result.data);
  }

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selected) return;
    const data = new FormData(event.currentTarget);
    const result = await run(() =>
      bff("POST", `people/students/${studentId}/guardians`, {
        guardian_id: selected.id,
        relationship: String(data.get("relationship") ?? "mother"),
        is_legal_guardian: data.get("is_legal_guardian") === "on",
        is_pedagogical: data.get("is_pedagogical") === "on",
        is_financial: data.get("is_financial") === "on",
        lives_with_student: data.get("lives_with_student") === "on",
      }),
    );
    if (result.ok) {
      setOpen(false);
      setSelected(null);
      setResults([]);
      setQuery("");
    }
  }

  return (
    <>
      <Button type="button" variant="secondary" onClick={() => setOpen(true)}>
        <Plus aria-hidden="true" />
        Vincular responsável
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent className="max-w-xl">
          <DialogTitle>Vincular responsável</DialogTitle>
          <DialogDescription>
            Busque a pessoa já cadastrada (por nome ou CPF). Se ela não existir, cadastre-a antes em
            Pessoas, para não duplicar o cadastro.
          </DialogDescription>
          <div className="flex gap-2">
            <Input
              aria-label="Buscar pessoa"
              placeholder="Nome ou CPF"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault();
                  void search();
                }
              }}
            />
            <Button type="button" variant="secondary" onClick={() => void search()}>
              <Search aria-hidden="true" />
              Buscar
            </Button>
          </div>
          {results.length > 0 && !selected ? (
            <ul className="border-border max-h-48 overflow-y-auto rounded-md border text-sm">
              {results.map((p) => (
                <li key={p.id}>
                  <button
                    type="button"
                    className="hover:bg-surface-muted w-full px-3 py-2 text-left"
                    onClick={() => setSelected(p)}
                  >
                    {p.display_name}
                    {p.birth_date ? ` · ${formatDate(p.birth_date)}` : ""}
                  </button>
                </li>
              ))}
            </ul>
          ) : null}
          {selected ? (
            <form onSubmit={onSubmit} className="flex flex-col gap-3" noValidate>
              <p className="text-sm">
                Pessoa: <strong>{selected.display_name}</strong>{" "}
                <button
                  type="button"
                  className="text-link underline"
                  onClick={() => setSelected(null)}
                >
                  trocar
                </button>
              </p>
              <FieldErrors error={error} />
              <label className="flex flex-col gap-1 text-sm">
                <span className="font-medium">Parentesco</span>
                <Select name="relationship" defaultValue="mother">
                  {RELATIONSHIPS.map((o) => (
                    <option key={o.value} value={o.value}>
                      {o.label}
                    </option>
                  ))}
                </Select>
              </label>
              <div className="grid gap-2 text-sm sm:grid-cols-2">
                {[
                  ["is_legal_guardian", "Responsável legal", true],
                  ["is_pedagogical", "Responsável pedagógico", true],
                  ["is_financial", "Responsável financeiro (padrão)", false],
                  ["lives_with_student", "Mora com o aluno", false],
                ].map(([name, label, checked]) => (
                  <label key={String(name)} className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      name={String(name)}
                      defaultChecked={Boolean(checked)}
                      className="size-4"
                    />
                    {String(label)}
                  </label>
                ))}
              </div>
              <div className="flex justify-end gap-2">
                <Button type="button" variant="secondary" onClick={() => setOpen(false)}>
                  Cancelar
                </Button>
                <Button type="submit" loading={pending}>
                  Vincular
                </Button>
              </div>
            </form>
          ) : null}
        </DialogContent>
      </Dialog>
    </>
  );
}

function Guardians({
  student,
  guardians,
  canManage,
}: {
  student: Student;
  guardians: Guardianship[];
  canManage: boolean;
}) {
  const [removing, setRemoving] = useState<Guardianship | null>(null);
  const { run, pending } = useAction();

  return (
    <section className="flex flex-col gap-3">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-sm font-semibold">Responsáveis</h3>
        {canManage ? <AddGuardianDialog studentId={student.id} /> : null}
      </div>
      {guardians.length === 0 ? (
        <p className="text-text-muted text-sm">Nenhum responsável vinculado.</p>
      ) : (
        <Table caption="Responsáveis do aluno">
          <THead>
            <tr>
              <Th>Pessoa</Th>
              <Th>Parentesco</Th>
              <Th>Papéis</Th>
              <Th>Acesso</Th>
              {canManage ? <Th>Ações</Th> : null}
            </tr>
          </THead>
          <TBody>
            {guardians.map((g) => (
              <tr key={g.id}>
                <Td>
                  <Link
                    href={`/app/pessoas/${g.guardian.id}`}
                    className="text-link font-medium hover:underline"
                  >
                    {g.guardian.display_name}
                  </Link>
                </Td>
                <Td>{labelOf(RELATIONSHIPS, g.relationship)}</Td>
                <Td>
                  {[
                    g.is_legal_guardian ? "Legal" : null,
                    g.is_pedagogical ? "Pedagógico" : null,
                    g.is_financial ? "Financeiro" : null,
                  ]
                    .filter(Boolean)
                    .join(", ") || "—"}
                </Td>
                <Td>
                  {g.access_restricted ? (
                    <StatusBadge tone="danger">Restrito por decisão</StatusBadge>
                  ) : (
                    <StatusBadge tone="neutral">Normal</StatusBadge>
                  )}
                </Td>
                {canManage ? (
                  <Td>
                    <Button
                      type="button"
                      variant="ghost"
                      aria-label={`Remover vínculo de ${g.guardian.display_name}`}
                      onClick={() => setRemoving(g)}
                    >
                      <Trash2 aria-hidden="true" />
                    </Button>
                  </Td>
                ) : null}
              </tr>
            ))}
          </TBody>
        </Table>
      )}
      <ConfirmDialog
        open={removing !== null}
        onOpenChange={(open) => !open && setRemoving(null)}
        title="Remover vínculo?"
        consequence="O vínculo deixa de valer e fica no histórico. Se for o único responsável legal de um aluno menor, o cadastro volta a ficar incompleto."
        confirmLabel="Remover vínculo"
        destructive
        loading={pending}
        onConfirm={async () => {
          if (!removing) return;
          const result = await run(() => bff("DELETE", `people/guardianships/${removing.id}`));
          if (result.ok) setRemoving(null);
        }}
      />
    </section>
  );
}

function Pickups({
  student,
  pickups,
  canManage,
}: {
  student: Student;
  pickups: Pickup[];
  canManage: boolean;
}) {
  const { run, pending, error } = useAction();

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const result = await run(() =>
      bff("POST", `people/students/${student.id}/pickups`, {
        name: String(data.get("name") ?? "").trim(),
        document_number: String(data.get("document_number") ?? "").trim(),
        relationship: String(data.get("relationship") ?? "").trim(),
        valid_until: String(data.get("valid_until") ?? "") || null,
      }),
    );
    if (result.ok) form.reset();
  }

  return (
    <section className="flex flex-col gap-3">
      <h3 className="text-sm font-semibold">Autorizados a buscar</h3>
      {pickups.length === 0 ? (
        <p className="text-text-muted text-sm">Ninguém além dos responsáveis.</p>
      ) : (
        <ul className="flex flex-col gap-1 text-sm">
          {pickups.map((p) => (
            <li key={p.id} className="flex items-center justify-between gap-2">
              <span>
                {p.name} ({p.relationship}) — documento {p.document_number}
                {p.valid_until ? ` · até ${formatDate(p.valid_until)}` : ""}
              </span>
              {canManage ? (
                <Button
                  type="button"
                  variant="ghost"
                  aria-label={`Remover autorização de ${p.name}`}
                  onClick={() => void run(() => bff("DELETE", `people/pickups/${p.id}`))}
                >
                  <Trash2 aria-hidden="true" />
                </Button>
              ) : null}
            </li>
          ))}
        </ul>
      )}
      {canManage ? (
        <form
          onSubmit={onSubmit}
          noValidate
          className="grid gap-2 sm:grid-cols-[1fr_10rem_10rem_10rem_auto]"
        >
          <div className="sm:col-span-5">
            <FieldErrors error={error} />
          </div>
          <Input name="name" aria-label="Nome do autorizado" placeholder="Nome" />
          <Input
            name="document_number"
            aria-label="Documento do autorizado"
            placeholder="Documento"
          />
          <Input name="relationship" aria-label="Relação com o aluno" placeholder="Relação" />
          <Input name="valid_until" type="date" aria-label="Validade da autorização" />
          <Button type="submit" variant="secondary" loading={pending}>
            Adicionar
          </Button>
        </form>
      ) : null}
    </section>
  );
}

function Accommodations({
  student,
  items,
  canManage,
}: {
  student: Student;
  items: Accommodation[];
  canManage: boolean;
}) {
  const { run, pending, error } = useAction();

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form);
    const result = await run(() =>
      bff("POST", `people/students/${student.id}/accommodations`, {
        description: String(data.get("description") ?? "").trim(),
        applies_to: String(data.get("applies_to") ?? "both"),
      }),
    );
    if (result.ok) form.reset();
  }

  return (
    <section className="flex flex-col gap-3">
      <div>
        <h3 className="text-sm font-semibold">Adaptações pedagógicas</h3>
        <p className="text-text-muted text-sm">
          Visíveis ao professor. Descreva a adaptação, sem diagnóstico nem CID.
        </p>
      </div>
      {items.length === 0 ? (
        <p className="text-text-muted text-sm">Nenhuma adaptação registrada.</p>
      ) : (
        <ul className="flex flex-col gap-1 text-sm">
          {items.map((a) => (
            <li key={a.id} className="flex items-center gap-2">
              <StatusBadge tone={a.is_active ? "info" : "neutral"}>
                {a.is_active ? labelOf(APPLIES_TO, a.applies_to) : "Encerrada"}
              </StatusBadge>
              {a.description}
            </li>
          ))}
        </ul>
      )}
      {canManage ? (
        <form onSubmit={onSubmit} noValidate className="grid gap-2 sm:grid-cols-[1fr_14rem_auto]">
          <div className="sm:col-span-3">
            <FieldErrors error={error} />
          </div>
          <Input
            name="description"
            aria-label="Nova adaptação"
            placeholder="Ex.: tempo adicional em avaliações"
          />
          <Select name="applies_to" aria-label="Onde a adaptação se aplica" defaultValue="both">
            {APPLIES_TO.map((o) => (
              <option key={o.value} value={o.value}>
                {o.label}
              </option>
            ))}
          </Select>
          <Button type="submit" variant="secondary" loading={pending}>
            Adicionar
          </Button>
        </form>
      ) : null}
    </section>
  );
}

/** Papel de aluno: RA, situação, pendências de cadastro, responsáveis, autorizados e adaptações. */
export function StudentPanel(props: StudentPanelProps) {
  const { student, canManage, units } = props;

  if (!student) {
    return canManage ? (
      <section className="border-border bg-surface flex flex-col gap-3 rounded-md border p-4">
        <h3 className="text-sm font-semibold">Cadastrar como aluno</h3>
        <p className="text-text-muted text-sm">
          O RA é gerado pela máscara da unidade. Aluno menor de idade precisa de responsável legal
          para ficar com o cadastro completo.
        </p>
        {units.length === 0 ? (
          <InlineAlert tone="warning" title="Nenhuma unidade disponível">
            Cadastre uma unidade ou peça acesso a uma unidade para cadastrar alunos.
          </InlineAlert>
        ) : null}
        <StudentForm personId={props.personId} student={null} units={units} />
      </section>
    ) : (
      <p className="text-text-muted text-sm">Esta pessoa não é aluno.</p>
    );
  }

  return (
    <div className="flex flex-col gap-6">
      <section className="border-border bg-surface flex flex-col gap-3 rounded-md border p-4">
        <div className="flex flex-wrap items-center gap-3">
          <h3 className="text-sm font-semibold">
            RA <span className="font-mono">{student.registration_number}</span>
          </h3>
          <StatusBadge tone={student.status === "active" ? "success" : "neutral"}>
            {labelOf(STUDENT_STATUS, student.status)}
          </StatusBadge>
          <StatusBadge tone={student.is_complete ? "success" : "warning"}>
            {student.is_complete ? "Cadastro completo" : "Cadastro incompleto"}
          </StatusBadge>
        </div>
        {student.pending.length > 0 ? (
          <InlineAlert tone="warning" title="Pendências do cadastro">
            {student.pending.map(pendingLabel).join(" · ")}. O aluno não pode ficar ativo enquanto
            houver pendências.
          </InlineAlert>
        ) : null}
        {canManage ? (
          <StudentForm personId={props.personId} student={student} units={units} />
        ) : null}
      </section>
      <Guardians student={student} guardians={props.guardians} canManage={canManage} />
      <Pickups student={student} pickups={props.pickups} canManage={canManage} />
      {props.accommodations !== null ? (
        <Accommodations
          student={student}
          items={props.accommodations}
          canManage={props.canManageAccommodations}
        />
      ) : null}
    </div>
  );
}
