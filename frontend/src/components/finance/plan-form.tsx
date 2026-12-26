"use client";

import { Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, type FormEvent, type ReactNode } from "react";

import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import {
  CHANGE_POLICIES,
  FINANCE,
  formatMonth,
  LATE_ENTRY,
  MAX_INSTALLMENTS,
  moneyField,
  moneyInput,
  PLANS,
  STACKINGS,
  type PaymentPlan,
  type PaymentPlanInput,
  type PlanOptions,
  type PreviewLine,
} from "@/lib/finance";
import { formatDate, formatMoney } from "@/lib/format";

function Group({ title, hint, children }: { title: string; hint?: string; children: ReactNode }) {
  return (
    <fieldset className="border-border bg-surface flex min-w-0 flex-col gap-4 rounded-md border p-4">
      <legend className="px-1 font-semibold">{title}</legend>
      {hint ? <p className="text-text-muted text-sm">{hint}</p> : null}
      {children}
    </fieldset>
  );
}

/** Condições de um plano de pagamento, com simulação das parcelas (T-152, HU-FIN-001). */
export function PlanForm({ plan, options }: { plan?: PaymentPlan; options: PlanOptions }) {
  const router = useRouter();
  const { run, pending, error } = useAction();
  const [form, setForm] = useState(() => ({
    name: plan?.name ?? "",
    unit_id: plan?.unit_id ?? (options.units.length === 1 ? options.units[0]!.id : ""),
    academic_period_id: plan?.academic_period_id ?? "",
    total_amount: moneyField(plan?.total_amount),
    installments_count: String(plan?.installments_count ?? 12),
    first_month: plan?.first_month.slice(0, 7) ?? "",
    due_day: String(plan?.due_day ?? 10),
    first_on_enrollment: plan?.first_on_enrollment ?? false,
    late_entry: plan?.late_entry ?? ("remaining" as const),
    exit_policy: plan?.exit_policy ?? ("cancel_future" as const),
    lock_policy: plan?.lock_policy ?? ("cancel_future" as const),
    late_fee_pct: moneyField(plan?.late_fee_pct ?? "2"),
    late_interest_pct: moneyField(plan?.late_interest_pct ?? "1"),
    punctuality_pct: moneyField(plan?.punctuality_pct ?? "0"),
    stacking: plan?.stacking ?? ("highest" as const),
    is_active: plan?.is_active ?? true,
    is_option: plan?.is_option ?? false,
  }));
  const [levels, setLevels] = useState<ReadonlySet<string>>(
    () => new Set((plan?.levels ?? []).map((x) => x.id)),
  );
  const [preview, setPreview] = useState<PreviewLine[] | null>(null);
  const [removing, setRemoving] = useState(false);
  const locked = plan?.is_in_use ?? false;
  const set = (change: Partial<typeof form>) => {
    setForm((old) => ({ ...old, ...change }));
    setPreview(null);
  };
  const err = (name: string) => {
    const message = error?.fieldErrors[name];
    return message ? { error: message } : {};
  };
  const periods = options.periods.filter((p) => p.unit_id === form.unit_id);
  // Um período já encerrado não vem nas opções; no plano salvo, ele continua visível.
  if (
    plan &&
    plan.unit_id === form.unit_id &&
    !periods.some((p) => p.id === plan.academic_period_id)
  )
    periods.push({
      id: plan.academic_period_id,
      name: plan.period_name,
      unit_id: plan.unit_id,
      start_date: plan.first_month,
    });

  const terms = {
    total_amount: moneyInput(form.total_amount),
    installments_count: Number(form.installments_count),
    first_month: form.first_month ? `${form.first_month}-01` : "",
    due_day: Number(form.due_day),
  };

  async function simulate() {
    const result = await run(() => bff<PreviewLine[]>("POST", "finance/plans/preview", terms), {
      refresh: false,
    });
    if (result.ok) setPreview(result.data);
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    const body: PaymentPlanInput = {
      ...form,
      ...terms,
      late_fee_pct: moneyInput(form.late_fee_pct),
      late_interest_pct: moneyInput(form.late_interest_pct),
      punctuality_pct: moneyInput(form.punctuality_pct),
      level_ids: [...levels],
    };
    const result = await run(
      () =>
        plan ? bff("PUT", `finance/plans/${plan.id}`, body) : bff("POST", "finance/plans", body),
      { refresh: false },
    );
    if (result.ok) router.push(PLANS);
  }

  async function remove() {
    const result = await run(() => bff("DELETE", `finance/plans/${plan!.id}`), { refresh: false });
    if (result.ok) router.push(PLANS);
    else setRemoving(false);
  }

  function toggle(id: string) {
    const next = new Set(levels);
    if (!next.delete(id)) next.add(id);
    setLevels(next);
  }

  function choosePeriod(id: string) {
    const start = periods.find((p) => p.id === id)?.start_date.slice(0, 7) ?? "";
    set({ academic_period_id: id, ...(form.first_month ? {} : { first_month: start }) });
  }

  const input = (
    name:
      | "total_amount"
      | "installments_count"
      | "first_month"
      | "due_day"
      | "late_fee_pct"
      | "late_interest_pct"
      | "punctuality_pct",
    label: string,
    props: React.ComponentProps<typeof Input>,
    hint?: string,
  ) => (
    <Field id={`plan-${name}`} label={label} {...(hint ? { hint } : {})} {...err(name)}>
      {(c) => (
        <Input
          {...c}
          {...props}
          value={form[name]}
          disabled={locked}
          onChange={(e) => set({ [name]: e.target.value })}
        />
      )}
    </Field>
  );
  const choice = <K extends "late_entry" | "exit_policy" | "lock_policy" | "stacking">(
    name: K,
    label: string,
    items: readonly { value: (typeof form)[K]; label: string }[],
  ) => (
    <Field id={`plan-${name}`} label={label} {...err(name)}>
      {(c) => (
        <Select
          {...c}
          value={form[name]}
          disabled={locked}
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
        title={plan ? plan.name : "Novo plano de pagamento"}
        breadcrumbs={[
          { label: "Financeiro", href: FINANCE },
          { label: "Planos de pagamento", href: PLANS },
          { label: plan ? plan.name : "Novo" },
        ]}
        actions={
          plan && !locked ? (
            <Button variant="ghost" onClick={() => setRemoving(true)}>
              <Trash2 aria-hidden="true" />
              Excluir
            </Button>
          ) : null
        }
      />
      <form onSubmit={submit} noValidate className="flex max-w-4xl flex-col gap-6">
        {locked ? (
          <InlineAlert tone="info" title="Este plano já está em uso">
            Ele tem parcelas geradas ou foi escolhido por uma família. Só o nome, o uso, a situação
            e as séries mudam. Para outras condições, crie outro plano.
          </InlineAlert>
        ) : null}
        <Group title="Identificação">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field id="plan-name" label="Nome" className="sm:col-span-2" {...err("name")}>
              {(c) => (
                <Input
                  {...c}
                  value={form.name}
                  maxLength={100}
                  autoComplete="off"
                  onChange={(e) => set({ name: e.target.value })}
                />
              )}
            </Field>
            <Field id="plan-unit" label="Unidade" {...err("unit_id")}>
              {(c) => (
                <Select
                  {...c}
                  value={form.unit_id}
                  disabled={locked}
                  onChange={(e) => set({ unit_id: e.target.value, academic_period_id: "" })}
                >
                  <option value="">Selecione</option>
                  {options.units.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.name}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
            <Field id="plan-period" label="Período letivo" {...err("academic_period_id")}>
              {(c) => (
                <Select
                  {...c}
                  value={form.academic_period_id}
                  disabled={locked || !form.unit_id}
                  onChange={(e) => choosePeriod(e.target.value)}
                >
                  <option value="">Selecione</option>
                  {periods.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
                </Select>
              )}
            </Field>
          </div>
          <Field
            id="plan-use"
            label="Uso do plano"
            hint={
              form.is_option
                ? "Aparece ao lado do principal na rematrícula pelo portal e só vale se for escolhido."
                : "Vale para as matrículas da secretaria e para quem não escolhe outro."
            }
          >
            {(c) => (
              <Select
                {...c}
                value={form.is_option ? "option" : "main"}
                onChange={(e) => set({ is_option: e.target.value === "option" })}
              >
                <option value="main">Principal da série</option>
                <option value="option">Opção para a família na rematrícula</option>
              </Select>
            )}
          </Field>
          <label className="flex min-h-11 items-center gap-2 text-sm">
            <input
              type="checkbox"
              className="size-4"
              checked={form.is_active}
              onChange={(e) => set({ is_active: e.target.checked })}
            />
            Ativo: pode ser usado nas novas matrículas
          </label>
        </Group>

        <Group title="Valor e vencimentos">
          <div className="grid gap-4 sm:grid-cols-2">
            {input("total_amount", "Valor total (R$)", {
              inputMode: "decimal",
              autoComplete: "off",
            })}
            {input("installments_count", "Número de parcelas", {
              type: "number",
              min: 1,
              max: MAX_INSTALLMENTS,
            })}
            {input("first_month", "Mês da primeira parcela", { type: "month" })}
            {input(
              "due_day",
              "Dia do vencimento",
              { type: "number", min: 1, max: 31 },
              "Em mês mais curto, vale o último dia.",
            )}
          </div>
          <label className="flex min-h-11 items-center gap-2 text-sm">
            <input
              type="checkbox"
              className="size-4"
              checked={form.first_on_enrollment}
              disabled={locked}
              onChange={(e) => set({ first_on_enrollment: e.target.checked })}
            />
            A primeira parcela vence no dia em que a matrícula é efetivada
          </label>
          <div className="flex flex-col gap-3">
            <Button
              variant="secondary"
              className="self-start"
              loading={pending}
              disabled={!terms.total_amount || !terms.first_month}
              onClick={() => void simulate()}
            >
              Simular parcelas
            </Button>
            {preview ? (
              <Table caption="Simulação das parcelas" className="max-w-lg">
                <THead>
                  <tr>
                    <Th>Parcela</Th>
                    <Th>Referente a</Th>
                    <Th>Vencimento</Th>
                    <Th className="text-right">Valor</Th>
                  </tr>
                </THead>
                <TBody>
                  {preview.map((x) => (
                    <tr key={x.sequence}>
                      <Td>{x.sequence}</Td>
                      <Td>{formatMonth(x.competence)}</Td>
                      <Td>{formatDate(x.due_date)}</Td>
                      <Td className="text-right tabular-nums">{formatMoney(x.amount)}</Td>
                    </tr>
                  ))}
                </TBody>
              </Table>
            ) : null}
          </div>
        </Group>

        <Group
          title="Atraso e descontos"
          hint="Confirme os limites legais de multa e juros com sua assessoria jurídica."
        >
          <div className="grid gap-4 sm:grid-cols-2">
            {input("late_fee_pct", "Multa por atraso (%)", {
              inputMode: "decimal",
              autoComplete: "off",
            })}
            {input(
              "late_interest_pct",
              "Juros por mês de atraso (%)",
              { inputMode: "decimal", autoComplete: "off" },
              "Cobrados por dia corrido.",
            )}
            {input(
              "punctuality_pct",
              "Desconto de pontualidade (%)",
              { inputMode: "decimal", autoComplete: "off" },
              "Vale até o vencimento, depois das bolsas e dos outros descontos.",
            )}
            {choice("stacking", "Com mais de uma bolsa ou desconto", STACKINGS)}
          </div>
        </Group>

        <Group
          title="Entrada e saída no meio do período"
          hint="Confirme estas regras com o contrato da escola e com a assessoria jurídica."
        >
          <div className="grid gap-4 sm:grid-cols-2">
            {choice("late_entry", "Quem entra depois do início paga", LATE_ENTRY)}
            {choice("exit_policy", "No cancelamento ou na transferência", CHANGE_POLICIES)}
            {choice("lock_policy", "No trancamento", CHANGE_POLICIES)}
          </div>
        </Group>

        <Group
          title="Séries"
          hint="Cada série tem um só plano principal ativo por unidade e período. As opções não têm limite."
        >
          {options.curricula.length === 0 ? (
            <p className="text-text-muted text-sm">Nenhuma matriz curricular publicada.</p>
          ) : (
            <ul className="divide-border divide-y">
              {options.curricula.map((c) => (
                <li key={c.id} className="py-3 first:pt-0 last:pb-0">
                  <p className="font-medium">{c.name}</p>
                  <div className="flex flex-wrap gap-x-5">
                    {c.levels.map((level) => (
                      <label key={level.id} className="flex min-h-11 items-center gap-2 text-sm">
                        <input
                          type="checkbox"
                          className="size-4"
                          checked={levels.has(level.id)}
                          aria-label={`${c.name}: ${level.name}`}
                          onChange={() => toggle(level.id)}
                        />
                        {level.name}
                      </label>
                    ))}
                  </div>
                </li>
              ))}
            </ul>
          )}
          {error?.fieldErrors.level_ids ? (
            <p className="text-danger text-sm font-medium">{error.fieldErrors.level_ids}</p>
          ) : null}
        </Group>

        {error ? (
          <InlineAlert tone="danger" title="Não foi possível continuar">
            {error.detail}
          </InlineAlert>
        ) : null}
        <div className="flex justify-end gap-2">
          <Button variant="secondary" onClick={() => router.push(PLANS)}>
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
        title="Excluir o plano"
        consequence="O plano é apagado e não pode ser recuperado. Nenhuma matrícula o usa."
        confirmLabel="Excluir"
        cancelLabel="Voltar"
        destructive
        loading={pending}
        onConfirm={() => void remove()}
      />
    </>
  );
}
