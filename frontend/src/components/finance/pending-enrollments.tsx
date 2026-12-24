"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import type { PendingList } from "@/lib/finance";
import { formatDate } from "@/lib/format";

type Result = components["schemas"]["GenerateInstallmentsResult"];

/** Matrículas ativas sem parcelas, com geração em lote. `month`: mês corrente (AAAA-MM). */
export function PendingEnrollments({ data, month }: { data: PendingList; month: string }) {
  const { run, pending, error } = useAction();
  const [selected, setSelected] = useState<ReadonlySet<string>>(new Set());
  const [start, setStart] = useState(month);
  const [done, setDone] = useState<Result | null>(null);
  const ready = data.items.filter((x) => x.has_plan);
  // Depois de gerar, a lista é recarregada: a seleção vale só para o que ainda está nela.
  const chosen = ready.filter((x) => selected.has(x.enrollment_id)).map((x) => x.enrollment_id);
  const isAll = ready.length > 0 && chosen.length === ready.length;

  function toggle(id: string) {
    const next = new Set(chosen);
    if (!next.delete(id)) next.add(id);
    setSelected(next);
  }

  async function generate() {
    setDone(null);
    const result = await run(() =>
      bff<Result>("POST", "finance/generate", {
        enrollment_ids: chosen,
        start_month: start ? `${start}-01` : null,
      }),
    );
    if (result.ok) setDone(result.data);
  }

  return (
    <div className="flex flex-col gap-4">
      {error ? (
        <InlineAlert tone="danger" title="Não foi possível gerar">
          {error.detail}
        </InlineAlert>
      ) : null}
      {done ? (
        <InlineAlert
          tone={done.skipped > 0 ? "warning" : "success"}
          title={`Parcelas geradas para ${done.generated} matrícula(s)`}
        >
          {done.skipped > 0
            ? `${done.skipped} ficaram sem parcelas: não há mês do plano a partir do escolhido, ou a matrícula mudou.`
            : "Elas já aparecem na lista de parcelas."}
        </InlineAlert>
      ) : null}
      {data.can_manage && ready.length > 0 ? (
        <div className="flex flex-wrap items-end gap-3">
          <Field
            id="pending-start"
            label="Cobrar a partir de"
            optional
            hint="Em branco, vale a regra do plano."
          >
            {(c) => (
              <Input {...c} type="month" value={start} onChange={(e) => setStart(e.target.value)} />
            )}
          </Field>
          <Button
            className="sm:mb-7"
            loading={pending}
            disabled={chosen.length === 0}
            onClick={() => void generate()}
          >
            Gerar parcelas ({chosen.length})
          </Button>
        </div>
      ) : null}
      {data.items.length > 0 ? (
        <Table caption="Matrículas sem parcelas">
          <THead>
            <tr>
              {data.can_manage ? (
                <Th>
                  <input
                    type="checkbox"
                    className="size-4"
                    aria-label="Selecionar todas as que têm plano"
                    checked={isAll}
                    disabled={ready.length === 0}
                    onChange={() =>
                      setSelected(new Set(isAll ? [] : ready.map((x) => x.enrollment_id)))
                    }
                  />
                </Th>
              ) : null}
              <Th>Aluno</Th>
              <Th>Série e período</Th>
              <Th>Matrícula efetivada em</Th>
              <Th>Plano</Th>
            </tr>
          </THead>
          <TBody>
            {data.items.map((x) => (
              <tr key={x.enrollment_id}>
                {data.can_manage ? (
                  <Td>
                    <input
                      type="checkbox"
                      className="size-4"
                      aria-label={`Selecionar ${x.student_name}`}
                      checked={chosen.includes(x.enrollment_id)}
                      disabled={!x.has_plan}
                      onChange={() => toggle(x.enrollment_id)}
                    />
                  </Td>
                ) : null}
                <Td>
                  <span className="font-medium">{x.student_name}</span>
                  <span className="text-text-muted block font-mono text-xs">
                    RA {x.registration_number}
                  </span>
                </Td>
                <Td>
                  {x.level_name}
                  <span className="text-text-muted block text-xs">
                    {x.period_name} · {x.unit_name}
                  </span>
                </Td>
                <Td>{formatDate(x.confirmed_on)}</Td>
                <Td>
                  <StatusBadge tone={x.has_plan ? "success" : "warning"}>
                    {x.has_plan ? "Pronta para gerar" : "Série sem plano"}
                  </StatusBadge>
                </Td>
              </tr>
            ))}
          </TBody>
        </Table>
      ) : null}
      {data.total > data.items.length ? (
        <p className="text-text-muted text-sm">
          Mostrando {data.items.length} de {data.total}. As demais aparecem depois que estas forem
          resolvidas.
        </p>
      ) : null}
    </div>
  );
}
