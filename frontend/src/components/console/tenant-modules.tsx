"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";

export interface ModuleRow {
  code: string;
  name: string;
  is_core: boolean;
  inPlan: boolean;
  effective: boolean;
  /** Exceção do tenant: `true`/`false`, ou `null` quando segue o plano. */
  override: boolean | null;
  reason: string;
}

function choiceOf(override: boolean | null): string {
  return override === null ? "plan" : override ? "on" : "off";
}

/** Módulos efetivos do tenant: plano + exceções (HU-PLT-002, RN-PLT-003). */
export function TenantModules({
  tenantId,
  rows,
  canManage,
}: {
  tenantId: string;
  rows: readonly ModuleRow[];
  canManage: boolean;
}) {
  const { run, pending, error } = useAction();
  const [saving, setSaving] = useState<string | null>(null);

  async function save(code: string, choice: string) {
    setSaving(code);
    await run(() =>
      bff("PUT", `platform/tenants/${tenantId}/modules/${code}`, {
        enabled: choice === "plan" ? null : choice === "on",
        reason: "Ajuste pelo Console",
      }),
    );
    setSaving(null);
  }

  return (
    <div className="flex flex-col gap-3">
      {error ? (
        <InlineAlert tone="danger" title="Não foi possível alterar o módulo">
          {error.detail}
        </InlineAlert>
      ) : null}
      <Table caption="Módulos da instituição">
        <THead>
          <tr>
            <Th>Módulo</Th>
            <Th>No plano</Th>
            <Th>Situação</Th>
            <Th>Regra</Th>
          </tr>
        </THead>
        <TBody>
          {rows.map((row) => (
            <tr key={row.code}>
              <Td>
                {row.name}
                <span className="text-text-muted block font-mono text-xs">{row.code}</span>
              </Td>
              <Td>{row.is_core ? "Sempre incluído" : row.inPlan ? "Sim" : "Não"}</Td>
              <Td>
                <StatusBadge tone={row.effective ? "success" : "neutral"}>
                  {row.effective ? "Habilitado" : "Desabilitado"}
                </StatusBadge>
              </Td>
              <Td>
                {row.is_core || !canManage ? (
                  row.override === null ? (
                    "Segue o plano"
                  ) : (
                    "Exceção"
                  )
                ) : (
                  <form
                    className="flex items-center gap-2"
                    onSubmit={(event) => {
                      event.preventDefault();
                      const choice = String(new FormData(event.currentTarget).get("choice"));
                      void save(row.code, choice);
                    }}
                  >
                    <label htmlFor={`module-${row.code}`} className="sr-only">
                      Regra do módulo {row.name}
                    </label>
                    <Select
                      id={`module-${row.code}`}
                      name="choice"
                      defaultValue={choiceOf(row.override)}
                      className="h-8 w-44 text-sm"
                    >
                      <option value="plan">Seguir o plano</option>
                      <option value="on">Habilitar (exceção)</option>
                      <option value="off">Desabilitar (exceção)</option>
                    </Select>
                    <Button
                      type="submit"
                      size="sm"
                      variant="secondary"
                      loading={pending && saving === row.code}
                    >
                      Salvar
                    </Button>
                  </form>
                )}
              </Td>
            </tr>
          ))}
        </TBody>
      </Table>
    </div>
  );
}
