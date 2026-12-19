"use client";

import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { InlineAlert } from "@/components/ui/inline-alert";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";

export interface ModuleOption {
  code: string;
  name: string;
  is_core: boolean;
}

/** Módulos incluídos no plano (RF-PLT-003). Os módulos-núcleo sempre ficam incluídos. */
export function PlanModulesDialog({
  planId,
  planName,
  modules,
  selected,
}: {
  planId: string;
  planName: string;
  modules: readonly ModuleOption[];
  selected: readonly string[];
}) {
  const [open, setOpen] = useState(false);
  const { run, pending, error, setError } = useAction();

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const codes = new FormData(event.currentTarget).getAll("modules").map(String);
    const result = await run(() =>
      bff("PUT", `platform/plans/${planId}/modules`, { modules: codes }),
    );
    if (result.ok) setOpen(false);
  }

  return (
    <Dialog
      open={open}
      onOpenChange={(value) => {
        setOpen(value);
        setError(null);
      }}
    >
      <Button size="sm" variant="secondary" onClick={() => setOpen(true)}>
        Editar módulos
      </Button>
      <DialogContent>
        <DialogTitle>Módulos do plano {planName}</DialogTitle>
        <DialogDescription>
          A mudança vale para todas as instituições do plano, exceto as que têm exceção própria.
        </DialogDescription>
        <form onSubmit={onSubmit} className="flex flex-col gap-4">
          {error ? (
            <InlineAlert tone="danger" title="Não foi possível salvar">
              {error.detail}
            </InlineAlert>
          ) : null}
          <fieldset className="flex flex-col gap-2">
            <legend className="sr-only">Módulos</legend>
            {modules.map((module) => (
              <label key={module.code} className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  name="modules"
                  value={module.code}
                  defaultChecked={module.is_core || selected.includes(module.code)}
                  disabled={module.is_core}
                  className="size-4"
                />
                {module.name}
                {module.is_core ? <span className="text-text-muted">(sempre incluído)</span> : null}
              </label>
            ))}
          </fieldset>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setOpen(false)}>
              Cancelar
            </Button>
            <Button type="submit" loading={pending}>
              Salvar módulos
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}
