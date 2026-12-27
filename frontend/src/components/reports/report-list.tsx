"use client";

import { useId, useState, type ReactNode } from "react";

import { ExportButtons } from "@/components/reports/export-buttons";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { INSTALLMENT_FILTERS } from "@/lib/finance";
import { PAYABLE_FILTERS } from "@/lib/payables";
import {
  monthRange,
  reportPath,
  STUDENT_STATUSES,
  type ReportPeriod,
  type ReportUnit,
} from "@/lib/reports";

/** Um relatório: o que traz, os filtros e a exportação. */
function ReportRow({
  title,
  description,
  path,
  disabled,
  hint,
  children,
}: {
  title: string;
  description: string;
  path: string;
  disabled?: boolean;
  hint?: string;
  children?: ReactNode;
}) {
  const id = useId();
  return (
    <section aria-labelledby={id} className="flex flex-col gap-3 p-4 sm:p-5">
      <div>
        <h3 id={id} className="font-semibold">
          {title}
        </h3>
        <p className="text-text-muted text-sm">{description}</p>
      </div>
      <div className="grid gap-3 sm:flex sm:flex-wrap sm:items-end">
        {children}
        {/* `contents`: a mensagem de erro ocupa a linha de baixo e os botões seguem alinhados aos campos. */}
        <ExportButtons path={path} report={title} disabled={disabled} className="contents" />
      </div>
      {disabled && hint ? <p className="text-text-muted text-sm">{hint}</p> : null}
    </section>
  );
}

function Labeled({
  label,
  className = "sm:w-52",
  children,
}: {
  label: string;
  className?: string;
  children: ReactNode;
}) {
  return (
    <label className={`flex flex-col gap-1 text-sm ${className}`}>
      <span className="font-medium">{label}</span>
      {children}
    </label>
  );
}

function Group({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section aria-label={title}>
      <h2 className="mb-2 text-base font-semibold">{title}</h2>
      <div className="border-border bg-surface divide-border divide-y rounded-md border">
        {children}
      </div>
    </section>
  );
}

function usePeriod(periods: readonly ReportPeriod[]) {
  const [periodId, setPeriodId] = useState(periods[0]?.id ?? "");
  const [groupId, setGroupId] = useState("");
  const [stageId, setStageId] = useState("");
  const period = periods.find((p) => p.id === periodId);
  function choosePeriod(id: string) {
    setPeriodId(id);
    setGroupId("");
    setStageId("");
  }
  return { period, groupId, setGroupId, stageId, setStageId, choosePeriod };
}

function PeriodFields({
  periods,
  state,
  emptyLabel,
}: {
  periods: readonly ReportPeriod[];
  state: ReturnType<typeof usePeriod>;
  /** Opção sem turma: "Todas" ou "Escolha a turma". */
  emptyLabel: string;
}) {
  const hasUnits = new Set(periods.map((p) => p.unit_name)).size > 1;
  return (
    <>
      <Labeled label="Período letivo" className="sm:w-56">
        <Select value={state.period?.id ?? ""} onChange={(e) => state.choosePeriod(e.target.value)}>
          {periods.map((p) => (
            <option key={p.id} value={p.id}>
              {hasUnits ? `${p.name} · ${p.unit_name}` : p.name}
            </option>
          ))}
        </Select>
      </Labeled>
      <Labeled label="Turma" className="sm:w-40">
        <Select value={state.groupId} onChange={(e) => state.setGroupId(e.target.value)}>
          <option value="">{emptyLabel}</option>
          {(state.period?.class_groups ?? []).map((g) => (
            <option key={g.id} value={g.id}>
              {g.name}
            </option>
          ))}
        </Select>
      </Labeled>
    </>
  );
}

const CHOOSE = "Escolha a turma";

function StudentsReport({ periods }: { periods: readonly ReportPeriod[] }) {
  const state = usePeriod(periods);
  const [status, setStatus] = useState("active");
  return (
    <ReportRow
      title="Lista de alunos"
      description="Turma, RA, nome, nascimento, série, turno e situação da matrícula."
      path={reportPath("enrollment/reports/students", {
        academic_period_id: state.period?.id ?? "",
        class_group_id: state.groupId,
        status,
      })}
    >
      <PeriodFields periods={periods} state={state} emptyLabel="Todas" />
      <Labeled label="Matrículas" className="sm:w-36">
        <Select value={status} onChange={(e) => setStatus(e.target.value)}>
          {STUDENT_STATUSES.map((s) => (
            <option key={s.value} value={s.value}>
              {s.label}
            </option>
          ))}
        </Select>
      </Labeled>
    </ReportRow>
  );
}

function FrequencyReport({ periods }: { periods: readonly ReportPeriod[] }) {
  const state = usePeriod(periods);
  return (
    <ReportRow
      title="Frequência por turma"
      description="Aulas dadas, faltas, percentual de presença e limite de faltas de cada aluno."
      path={`academic/reports/classes/${state.groupId}/frequency`}
      disabled={!state.groupId}
      hint={`${CHOOSE} para exportar.`}
    >
      <PeriodFields periods={periods} state={state} emptyLabel={CHOOSE} />
    </ReportRow>
  );
}

function GradesReport({ periods }: { periods: readonly ReportPeriod[] }) {
  const state = usePeriod(periods);
  return (
    <ReportRow
      title="Ata de notas"
      description="Notas por disciplina, de uma etapa já fechada ou do resultado final apurado."
      path={reportPath(`academic/reports/classes/${state.groupId}/grades`, {
        stage_id: state.stageId,
      })}
      disabled={!state.groupId}
      hint={`${CHOOSE} para exportar.`}
    >
      <PeriodFields periods={periods} state={state} emptyLabel={CHOOSE} />
      <Labeled label="Notas de" className="sm:w-40">
        <Select value={state.stageId} onChange={(e) => state.setStageId(e.target.value)}>
          <option value="">Resultado final</option>
          {(state.period?.stages ?? []).map((s) => (
            <option key={s.id} value={s.id}>
              {s.name}
            </option>
          ))}
        </Select>
      </Labeled>
    </ReportRow>
  );
}

function UnitField({
  units,
  value,
  onChange,
}: {
  units: readonly ReportUnit[];
  value: string;
  onChange: (value: string) => void;
}) {
  if (units.length < 2) return null;
  return (
    <Labeled label="Unidade" className="sm:w-48">
      <Select value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">Todas</option>
        {units.map((u) => (
          <option key={u.id} value={u.id}>
            {u.name}
          </option>
        ))}
      </Select>
    </Labeled>
  );
}

function DelinquencyReport({ units }: { units: readonly ReportUnit[] }) {
  const [unit, setUnit] = useState("");
  return (
    <ReportRow
      title="Inadimplência"
      description="Responsáveis com parcelas vencidas hoje, valor atualizado, maior atraso e último lembrete."
      path={reportPath("finance/reports/delinquency", { unit })}
    >
      <UnitField units={units} value={unit} onChange={setUnit} />
    </ReportRow>
  );
}

/** Relatório por vencimento, com unidade e situação: parcelas ou contas a pagar. */
function DueReport({
  units,
  today,
  title,
  description,
  path,
  filters,
}: {
  units: readonly ReportUnit[];
  today: string;
  title: string;
  description: string;
  path: string;
  filters: readonly { value: string; label: string }[];
}) {
  const month = monthRange(today);
  const [unit, setUnit] = useState("");
  const [status, setStatus] = useState("");
  const [from, setFrom] = useState(month.from);
  const [to, setTo] = useState(month.to);
  const isInverted = Boolean(from && to && from > to);
  return (
    <ReportRow
      title={title}
      description={description}
      path={reportPath(path, {
        unit,
        status,
        due_from: from,
        due_to: to,
      })}
      disabled={isInverted}
      hint="A data final precisa ser igual ou posterior à inicial."
    >
      <UnitField units={units} value={unit} onChange={setUnit} />
      <Labeled label="Vence de" className="sm:w-40">
        <Input type="date" value={from} onChange={(e) => setFrom(e.target.value)} />
      </Labeled>
      <Labeled label="Vence até" className="sm:w-40">
        <Input type="date" value={to} onChange={(e) => setTo(e.target.value)} />
      </Labeled>
      <Labeled label="Situação" className="sm:w-40">
        <Select value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">Todas</option>
          {filters.map((f) => (
            <option key={f.value} value={f.value}>
              {f.label}
            </option>
          ))}
        </Select>
      </Labeled>
    </ReportRow>
  );
}

export interface ReportListProps {
  /** Ausente = sem permissão para o relatório; lista vazia = sem turma ou unidade no escopo. */
  studentPeriods?: readonly ReportPeriod[];
  classPeriods?: readonly ReportPeriod[];
  financeUnits?: readonly ReportUnit[];
  delinquency: boolean;
  installments: boolean;
  payables: boolean;
  /** Hoje (AAAA-MM-DD), calculado no servidor. */
  today: string;
}

/** Relatórios que o perfil pode exportar, com os filtros de cada um (T-195). */
export function ReportList({
  studentPeriods,
  classPeriods,
  financeUnits,
  delinquency,
  installments,
  payables,
  today,
}: ReportListProps) {
  const hasStudents = Boolean(studentPeriods?.length);
  const hasClasses = Boolean(classPeriods?.length);
  return (
    <div className="flex max-w-5xl flex-col gap-6">
      {studentPeriods || classPeriods ? (
        <Group title="Alunos e turmas">
          {studentPeriods && hasStudents ? <StudentsReport periods={studentPeriods} /> : null}
          {classPeriods && hasClasses ? (
            <>
              <FrequencyReport periods={classPeriods} />
              <GradesReport periods={classPeriods} />
            </>
          ) : null}
          {!hasStudents && !hasClasses ? (
            <p className="text-text-muted p-4 text-sm">
              Nenhuma turma nas unidades do seu perfil. Os relatórios aparecem quando a primeira
              turma for criada.
            </p>
          ) : null}
        </Group>
      ) : null}
      {financeUnits ? (
        <Group title="Financeiro">
          {delinquency ? <DelinquencyReport units={financeUnits} /> : null}
          {installments ? (
            <DueReport
              units={financeUnits}
              today={today}
              title="Parcelas por período"
              description="Parcelas pelo vencimento, com valor, desconto, situação e pagamento."
              path="finance/reports/installments"
              filters={INSTALLMENT_FILTERS}
            />
          ) : null}
          {payables ? (
            <DueReport
              units={financeUnits}
              today={today}
              title="Contas a pagar"
              description="Contas pelo vencimento, com fornecedor, categoria, situação e pagamento."
              path="finance/reports/payables"
              filters={PAYABLE_FILTERS}
            />
          ) : null}
        </Group>
      ) : null}
    </div>
  );
}
