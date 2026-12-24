"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { StatusBadge } from "@/components/ui/status-badge";
import { formatGrade, type Scheme } from "@/lib/academic";
import type { components } from "@/lib/api/schema";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";

type Result = components["schemas"]["Simulation"];

/** Testa as regras do formulário com notas fictícias; o cálculo é o mesmo do diário. */
export function SchemeSimulator({ scheme }: { scheme: Scheme }) {
  const { run, pending, error } = useAction();
  const [stages, setStages] = useState([
    { average: "7", recovery: "" },
    { average: "5", recovery: "" },
    { average: "6", recovery: "" },
    { average: "8", recovery: "" },
  ]);
  // O resultado vale só para as regras e notas com que foi calculado.
  const [shown, setShown] = useState<{ input: string; result: Result } | null>(null);
  // Etapa sem média encerra a lista: as seguintes ainda não aconteceram.
  const blank = stages.findIndex((s) => !s.average.trim());
  const body = {
    scheme,
    stages: stages.slice(0, blank < 0 ? undefined : blank).map((s) => ({
      average: s.average.trim().replace(",", "."),
      recovery: s.recovery.trim().replace(",", ".") || null,
    })),
  };
  const input = JSON.stringify(body);
  const result = shown?.input === input ? shown.result : null;

  async function simulate() {
    const answer = await run(() => bff<Result>("POST", "academic/grading-schemes/simulate", body), {
      refresh: false,
    });
    if (answer.ok) setShown({ input, result: answer.data });
  }

  function edit(index: number, change: Partial<(typeof stages)[number]>) {
    setStages(stages.map((s, i) => (i === index ? { ...s, ...change } : s)));
  }

  return (
    <section
      aria-labelledby="simulator-title"
      className="border-border bg-surface-muted flex flex-col gap-4 rounded-md border p-4"
    >
      <div>
        <h2 id="simulator-title" className="font-semibold">
          Simulador
        </h2>
        <p className="text-text-muted text-sm">
          Confira as regras com notas de exemplo antes de salvar. Nada é gravado.
        </p>
      </div>
      <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {stages.map((s, i) => (
          <li
            key={i}
            className="border-border bg-surface flex flex-col gap-2 rounded-md border p-3 text-sm"
          >
            <p className="font-medium">{i + 1}ª etapa</p>
            <label className="flex flex-col gap-1">
              Média
              <Input
                aria-label={`Média da ${i + 1}ª etapa`}
                inputMode="decimal"
                value={s.average}
                onChange={(e) => edit(i, { average: e.target.value })}
              />
            </label>
            {scheme.recovery_policy === "none" ? null : (
              <label className="flex flex-col gap-1">
                Recuperação
                <Input
                  aria-label={`Recuperação da ${i + 1}ª etapa`}
                  inputMode="decimal"
                  value={s.recovery}
                  onChange={(e) => edit(i, { recovery: e.target.value })}
                />
              </label>
            )}
          </li>
        ))}
      </ul>
      {error ? (
        <InlineAlert tone="danger" title="Não foi possível simular">
          {error.detail}
        </InlineAlert>
      ) : null}
      <div className="flex flex-wrap items-center gap-4">
        <Button variant="secondary" loading={pending} onClick={() => void simulate()}>
          Simular
        </Button>
        <div aria-live="polite" className="flex flex-wrap items-center gap-3 text-sm">
          {result ? (
            <>
              <span>Etapas: {result.stages.map((s) => formatGrade(s.result)).join(" · ")}</span>
              <strong>Ano: {formatGrade(result.year_average)}</strong>
              <StatusBadge tone={result.is_passing ? "success" : "danger"}>
                {result.is_passing ? "Atinge a nota mínima" : "Abaixo da nota mínima"}
              </StatusBadge>
            </>
          ) : null}
        </div>
      </div>
    </section>
  );
}
