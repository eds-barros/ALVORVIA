"use client";

import { Pencil } from "lucide-react";
import { useState, type FormEvent } from "react";

import { optionalError } from "@/components/access/invite-user-dialog";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { StatusBadge } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { bff, type BffError } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { formatParameterValue, parameterOrigin, parseParameterInput } from "@/lib/institution";

type Parameter = components["schemas"]["Parameter"];

const GROUPS: Record<string, string> = {
  appearance: "Aparência",
  academic: "Acadêmico",
  calendar: "Calendário",
  finance: "Financeiro",
  registration: "Matrícula",
  enrollment: "Matrícula",
  privacy: "Privacidade",
};

const INVALID: BffError = {
  status: 422,
  code: "invalid_parameter_value",
  detail: "Valor inválido para o tipo do parâmetro.",
  fieldErrors: { value: "Valor inválido para o tipo do parâmetro." },
  retryAfterSeconds: null,
};

function ParameterDialog({
  parameter,
  unitId,
  scopeLabel,
  onClose,
}: {
  parameter: Parameter;
  unitId: string | null;
  scopeLabel: string;
  onClose: () => void;
}) {
  const { run, pending, error, setError } = useAction();
  const own = unitId ? parameter.has_unit_value : parameter.has_institution_value;
  const current = unitId ? parameter.unit_value : parameter.institution_value;
  const initial = own ? current : parameter.value;

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const raw = String(new FormData(event.currentTarget).get("value") ?? "");
    const value = parseParameterInput(parameter, raw);
    if (value === undefined) {
      setError(INVALID);
      return;
    }
    const result = await run(() =>
      bff("PUT", `institution/parameters/${parameter.code}`, { unit_id: unitId, value }),
    );
    if (result.ok) onClose();
  }

  async function restore() {
    const query = unitId ? `?unit_id=${unitId}` : "";
    const result = await run(() =>
      bff("DELETE", `institution/parameters/${parameter.code}${query}`),
    );
    if (result.ok) onClose();
  }

  const limits = [
    parameter.min_value !== null ? `mínimo ${parameter.min_value.replace(".", ",")}` : null,
    parameter.max_value !== null ? `máximo ${parameter.max_value.replace(".", ",")}` : null,
  ]
    .filter(Boolean)
    .join(", ");
  const hint = [parameter.description, limits ? `Limites: ${limits}.` : null]
    .filter(Boolean)
    .join(" ");

  return (
    <Dialog open onOpenChange={(value) => (value ? undefined : onClose())}>
      <DialogContent>
        <DialogTitle>{parameter.name}</DialogTitle>
        <DialogDescription>
          Valor para {scopeLabel}. A alteração fica registrada na auditoria.
        </DialogDescription>
        <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
          {error && error.code !== "invalid_parameter_value" ? (
            <InlineAlert tone="danger" title="Não foi possível salvar">
              {error.detail}
            </InlineAlert>
          ) : null}
          {parameter.pending_validation ? (
            <InlineAlert tone="warning" title="A VALIDAR">
              {parameter.pending_validation}
            </InlineAlert>
          ) : null}
          <Field
            id="parameter-value"
            label="Valor"
            hint={hint}
            optional={parameter.nullable}
            {...optionalError(error?.fieldErrors.value)}
          >
            {(control) =>
              parameter.type === "bool" ? (
                <Select {...control} name="value" defaultValue={initial ? "true" : "false"}>
                  <option value="true">Sim</option>
                  <option value="false">Não</option>
                </Select>
              ) : (
                <Input
                  {...control}
                  name="value"
                  inputMode={parameter.type === "str" ? "text" : "decimal"}
                  defaultValue={
                    initial === null || initial === undefined
                      ? ""
                      : formatParameterValue(parameter, initial)
                  }
                />
              )
            }
          </Field>
          <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-between">
            {own ? (
              <Button variant="ghost" onClick={restore} disabled={pending}>
                {unitId ? "Usar o valor da instituição" : "Restaurar o padrão"}
              </Button>
            ) : (
              <span />
            )}
            <div className="flex justify-end gap-2">
              <Button variant="secondary" onClick={onClose}>
                Cancelar
              </Button>
              <Button type="submit" loading={pending}>
                Salvar
              </Button>
            </div>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export interface ParameterTableProps {
  parameters: readonly Parameter[];
  unitId: string | null;
  scopeLabel: string;
  canManage: boolean;
}

/** Parâmetros resolvidos com a origem do valor (unidade → instituição → padrão; HU-NUC-004). */
export function ParameterTable({ parameters, unitId, scopeLabel, canManage }: ParameterTableProps) {
  const [editing, setEditing] = useState<Parameter | null>(null);
  const visible = unitId ? parameters.filter((p) => p.unit_scope) : parameters;

  return (
    <>
      <Table caption={`Parâmetros — ${scopeLabel}`}>
        <THead>
          <tr>
            <Th>Parâmetro</Th>
            <Th>Grupo</Th>
            <Th>Valor em uso</Th>
            <Th>Origem</Th>
            {canManage ? <Th className="text-right">Ações</Th> : null}
          </tr>
        </THead>
        <TBody>
          {visible.map((p) => {
            const origin = parameterOrigin(p.origin);
            return (
              <tr key={p.code}>
                <Td>
                  <span className="font-medium">{p.name}</span>
                  <span className="text-text-muted block text-xs">{p.description}</span>
                  {p.pending_validation ? (
                    <span className="text-warning block text-xs font-medium">
                      A VALIDAR: {p.pending_validation}
                    </span>
                  ) : null}
                </Td>
                <Td>{GROUPS[p.group] ?? p.group}</Td>
                <Td className="font-mono text-sm">{formatParameterValue(p, p.value)}</Td>
                <Td>
                  <StatusBadge tone={origin.tone}>{origin.label}</StatusBadge>
                </Td>
                {canManage ? (
                  <Td className="text-right">
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => setEditing(p)}
                      aria-label={`Alterar ${p.name}`}
                    >
                      <Pencil aria-hidden="true" />
                    </Button>
                  </Td>
                ) : null}
              </tr>
            );
          })}
        </TBody>
      </Table>
      {editing ? (
        <ParameterDialog
          parameter={editing}
          unitId={unitId}
          scopeLabel={scopeLabel}
          onClose={() => setEditing(null)}
        />
      ) : null}
    </>
  );
}
