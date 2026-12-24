"use client";

import { Eye, Lock, Trash2 } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import type { components } from "@/lib/api/schema";
import { bff, redirectToLogin, type BffError, type BffResult } from "@/lib/client/bff";
import { labelOf, SPECIAL_NEEDS } from "@/lib/people";

type Health = components["schemas"]["Health"];
type HealthRecord = components["schemas"]["HealthRecord"];

const HEALTH_FIELDS: ReadonlyArray<[keyof HealthRecord, string, boolean]> = [
  ["blood_type", "Tipo sanguíneo", false],
  ["allergies", "Alergias", true],
  ["continuous_medications", "Medicamentos de uso contínuo", true],
  ["dietary_restrictions", "Restrições alimentares", true],
  ["health_plan_name", "Plano de saúde", false],
  ["health_plan_number", "Número da carteirinha", false],
  ["clinical_notes", "Observações clínicas", true],
];

export interface HealthPanelProps {
  personId: string;
  /** Quem não edita (Direção, Administrador) precisa justificar cada consulta. */
  canManage: boolean;
}

function errorText(error: BffError): string {
  const fields = Object.values(error.fieldErrors);
  return fields.length ? fields.join(" · ") : error.detail;
}

/** Saúde e necessidades especiais (dado sensível): só carrega quando a pessoa pede, e a consulta é auditada. */
export function HealthPanel({ personId, canManage }: HealthPanelProps) {
  const [data, setData] = useState<Health | null>(null);
  const [reason, setReason] = useState("");
  const [error, setError] = useState<BffError | null>(null);
  const [pending, setPending] = useState(false);

  async function call<T>(promise: Promise<BffResult<T>>): Promise<BffResult<T>> {
    setPending(true);
    setError(null);
    const result = await promise;
    setPending(false);
    if (!result.ok) {
      if (result.error.status === 401) redirectToLogin();
      else setError(result.error);
    }
    return result;
  }

  async function reveal(event?: FormEvent) {
    event?.preventDefault();
    const result = await call(bff<Health>("POST", `people/${personId}/health/read`, { reason }));
    if (result.ok) setData(result.data);
  }

  async function saveRecord(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const body = Object.fromEntries(
      HEALTH_FIELDS.map(([name]) => [name, String(form.get(name) ?? "")]),
    );
    const result = await call(bff<HealthRecord>("PUT", `people/${personId}/health`, body));
    if (result.ok && data) setData({ ...data, record: result.data });
  }

  async function addNeed(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const formElement = event.currentTarget;
    const form = new FormData(formElement);
    const result = await call(
      bff("POST", `people/${personId}/special-needs`, {
        category: String(form.get("category") ?? "other"),
        diagnosis_description: String(form.get("diagnosis_description") ?? ""),
        cid_code: String(form.get("cid_code") ?? ""),
        has_medical_report: form.get("has_medical_report") === "on",
      }),
    );
    if (result.ok) {
      formElement.reset();
      await reveal();
    }
  }

  async function removeNeed(id: string) {
    const result = await call(bff("DELETE", `people/special-needs/${id}`));
    if (result.ok) await reveal();
  }

  if (!data) {
    return (
      <section className="border-border bg-surface flex max-w-2xl flex-col gap-3 rounded-md border p-4">
        <div className="flex items-center gap-2">
          <Lock className="text-text-muted size-5" aria-hidden="true" />
          <h3 className="text-sm font-semibold">Dados sensíveis</h3>
        </div>
        <p className="text-text-muted text-sm">
          Saúde e necessidades especiais são dados pessoais sensíveis (LGPD). Cada consulta fica
          registrada na auditoria{canManage ? "." : ", com a justificativa informada."}
        </p>
        {error ? (
          <InlineAlert tone="danger" title="Consulta não realizada">
            {errorText(error)}
          </InlineAlert>
        ) : null}
        <form onSubmit={reveal} className="flex flex-col gap-2 sm:flex-row sm:items-end" noValidate>
          {!canManage ? (
            <label className="flex flex-1 flex-col gap-1 text-sm">
              <span className="font-medium">Justificativa da consulta</span>
              <Input
                value={reason}
                onChange={(e) => setReason(e.target.value)}
                placeholder="Ex.: atendimento de emergência na escola"
                maxLength={500}
              />
            </label>
          ) : null}
          <Button type="submit" loading={pending}>
            <Eye aria-hidden="true" />
            Exibir dados de saúde
          </Button>
        </form>
      </section>
    );
  }

  const record = data.record;
  return (
    <div className="flex flex-col gap-6">
      {error ? (
        <InlineAlert tone="danger" title="Não foi possível salvar">
          {errorText(error)}
        </InlineAlert>
      ) : null}
      <section className="border-border bg-surface flex flex-col gap-3 rounded-md border p-4">
        <h3 className="text-sm font-semibold">Ficha de saúde</h3>
        {canManage ? (
          <form onSubmit={saveRecord} className="grid gap-3 sm:grid-cols-2" noValidate>
            {HEALTH_FIELDS.map(([name, label, long]) => (
              <label
                key={name}
                className={`flex flex-col gap-1 text-sm ${long ? "sm:col-span-2" : ""}`}
              >
                <span className="font-medium">{label}</span>
                {long ? (
                  <textarea
                    name={name}
                    defaultValue={String(record?.[name] ?? "")}
                    rows={2}
                    className="border-text-muted/75 bg-surface rounded-md border px-3 py-2 text-sm"
                  />
                ) : (
                  <Input name={name} defaultValue={String(record?.[name] ?? "")} />
                )}
              </label>
            ))}
            <div className="sm:col-span-2">
              <Button type="submit" loading={pending}>
                Salvar ficha de saúde
              </Button>
            </div>
          </form>
        ) : record ? (
          <dl className="grid gap-3 text-sm sm:grid-cols-2">
            {HEALTH_FIELDS.map(([name, label]) => (
              <div key={name}>
                <dt className="text-text-muted">{label}</dt>
                <dd className="whitespace-pre-line">{String(record[name] ?? "") || "—"}</dd>
              </div>
            ))}
          </dl>
        ) : (
          <p className="text-text-muted text-sm">Ficha de saúde não preenchida.</p>
        )}
      </section>

      <section className="border-border bg-surface flex flex-col gap-3 rounded-md border p-4">
        <h3 className="text-sm font-semibold">Necessidades especiais</h3>
        {data.special_needs.length === 0 ? (
          <p className="text-text-muted text-sm">Nenhuma registrada.</p>
        ) : (
          <ul className="flex flex-col gap-2 text-sm">
            {data.special_needs.map((n) => (
              <li key={n.id} className="flex items-start justify-between gap-2">
                <span>
                  <strong>{labelOf(SPECIAL_NEEDS, n.category)}</strong>
                  {n.cid_code ? ` · CID ${n.cid_code}` : ""}
                  {n.has_medical_report ? " · com laudo" : ""}
                  {n.diagnosis_description ? (
                    <span className="text-text-muted block">{n.diagnosis_description}</span>
                  ) : null}
                </span>
                {canManage ? (
                  <Button
                    type="button"
                    variant="ghost"
                    aria-label={`Remover ${labelOf(SPECIAL_NEEDS, n.category)}`}
                    onClick={() => void removeNeed(n.id)}
                  >
                    <Trash2 aria-hidden="true" />
                  </Button>
                ) : null}
              </li>
            ))}
          </ul>
        )}
        {canManage ? (
          <form onSubmit={addNeed} className="grid gap-2 sm:grid-cols-2" noValidate>
            <label className="flex flex-col gap-1 text-sm">
              <span className="font-medium">Categoria</span>
              <Select name="category" defaultValue="autism">
                {SPECIAL_NEEDS.map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
              </Select>
            </label>
            <label className="flex flex-col gap-1 text-sm">
              <span className="font-medium">CID (opcional)</span>
              <Input name="cid_code" maxLength={20} />
            </label>
            <label className="flex flex-col gap-1 text-sm sm:col-span-2">
              <span className="font-medium">Descrição do diagnóstico (opcional)</span>
              <Input name="diagnosis_description" />
            </label>
            <label className="flex items-center gap-2 text-sm">
              <input type="checkbox" name="has_medical_report" className="size-4" />
              Possui laudo (anexe na aba Documentos)
            </label>
            <div>
              <Button type="submit" variant="secondary" loading={pending}>
                Adicionar necessidade
              </Button>
            </div>
          </form>
        ) : null}
      </section>
    </div>
  );
}
