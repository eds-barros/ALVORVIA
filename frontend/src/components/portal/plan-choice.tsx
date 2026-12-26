import type { components } from "@/lib/api/schema";
import { formatPercent } from "@/lib/finance";
import { formatDate, formatMoney } from "@/lib/format";
import { planHeadline } from "@/lib/portal";

type Offer = components["schemas"]["PlanOffer"];

const firstDue = (plan: Offer) =>
  plan.first_on_enrollment
    ? "quando a escola confirmar"
    : formatDate(plan.installments[0]?.due_date);

function Conditions({ plan }: { plan: Offer }) {
  const isSingle = plan.installments.length === 1;
  return (
    <span className="text-text-muted block text-xs">
      {isSingle
        ? `Vence ${plan.first_on_enrollment ? "" : "em "}${firstDue(plan)}`
        : `Total de ${formatMoney(plan.total_amount)}. A primeira vence ${plan.first_on_enrollment ? "" : "em "}${firstDue(plan)}`}
      {Number(plan.punctuality_pct) > 0
        ? `. Desconto de ${formatPercent(plan.punctuality_pct)} em cada parcela paga até o vencimento`
        : ""}
      .
    </span>
  );
}

function Schedule({ plan }: { plan: Offer }) {
  if (plan.installments.length === 1) return null;
  return (
    <details className="px-3 pb-3 text-sm">
      <summary className="text-link w-fit cursor-pointer py-1 font-medium">Ver parcelas</summary>
      <ol aria-label={`Parcelas de ${plan.name}`} className="divide-border mt-1 divide-y">
        {plan.installments.map((x, i) => (
          <li key={x.sequence} className="flex justify-between gap-3 py-1.5">
            <span>
              {i === 0 && plan.first_on_enrollment ? "Na confirmação" : formatDate(x.due_date)}
            </span>
            <span className="tabular-nums">{formatMoney(x.amount)}</span>
          </li>
        ))}
      </ol>
    </details>
  );
}

/** Plano de pagamento da rematrícula (T-422, RF-POR-005). Com um só plano, os valores são informativos. */
export function PlanChoice({
  plans,
  name,
  value,
  onChange,
}: {
  plans: readonly Offer[];
  name: string;
  value: string;
  onChange: (id: string) => void;
}) {
  const only = plans.length === 1;
  const Row = only ? "div" : "label";
  return (
    <fieldset className="flex min-w-0 flex-col gap-2">
      <legend className="mb-2 text-sm font-medium">Plano de pagamento</legend>
      {plans.map((plan) => (
        <div key={plan.id} className="border-border rounded-md border">
          <Row
            className={`flex items-center gap-3 rounded-md p-3 text-sm ${only ? "" : "hover:bg-surface-muted cursor-pointer"}`}
          >
            {only ? null : (
              <input
                type="radio"
                name={name}
                value={plan.id}
                checked={value === plan.id}
                onChange={() => onChange(plan.id)}
              />
            )}
            <span className="min-w-0 flex-1">
              <span className="flex flex-wrap justify-between gap-x-3">
                <span className="font-medium">{plan.name}</span>
                <span className="font-semibold tabular-nums">{planHeadline(plan)}</span>
              </span>
              <Conditions plan={plan} />
            </span>
          </Row>
          <Schedule plan={plan} />
        </div>
      ))}
      <p className="text-text-muted text-xs">
        Valores sem bolsas e descontos, que a escola aplica depois. Se a confirmação demorar, os
        primeiros vencimentos podem mudar.
      </p>
    </fieldset>
  );
}
