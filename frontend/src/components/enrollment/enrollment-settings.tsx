"use client";

import { Plus, Trash2 } from "lucide-react";
import { useRef, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import type { components } from "@/lib/api/schema";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { HOLDERS } from "@/lib/enrollment";
import { formatDateTime } from "@/lib/format";

type S = components["schemas"];
type Requirement = S["DocumentRequirement"];

const holderLabel = (value: string) => HOLDERS.find((h) => h.value === value)?.label ?? value;

/** Documentos exigidos por titular e, se preciso, por curso (RN-MAT-006). */
export function RequirementsSettings({
  settings,
  programs,
}: {
  settings: S["RequirementSettings"];
  programs: { id: string; name: string }[];
}) {
  const { run, pending, error, setError } = useAction();
  const [removing, setRemoving] = useState<Requirement | null>(null);

  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    await run(() =>
      bff("POST", "enrollment/document-requirements", {
        kind: form.get("kind"),
        holder: form.get("holder"),
        program_id: form.get("program_id") || null,
      }),
    );
  }

  return (
    <div className="flex flex-col gap-4">
      {error && !removing ? (
        <InlineAlert tone="danger" title="Não foi possível salvar">
          {error.detail}
        </InlineAlert>
      ) : null}
      {settings.requirements.length === 0 ? (
        <p className="text-text-muted text-sm">
          Nenhum documento exigido. Sem exigências, só o contrato condiciona a efetivação.
        </p>
      ) : (
        <ul aria-label="Documentos exigidos" className="divide-border flex flex-col divide-y">
          {settings.requirements.map((r) => (
            <li key={r.id} className="flex items-center gap-3 py-2 text-sm">
              <span className="flex-1">
                <span className="font-medium">{r.kind_label}</span>
                <span className="text-text-muted block text-xs">
                  {holderLabel(r.holder)} · {r.program_name || "Todos os cursos"}
                </span>
              </span>
              <Button
                variant="ghost"
                aria-label={`Deixar de exigir ${r.kind_label} (${holderLabel(r.holder)})`}
                onClick={() => {
                  setError(null);
                  setRemoving(r);
                }}
              >
                <Trash2 aria-hidden="true" />
              </Button>
            </li>
          ))}
        </ul>
      )}
      <form onSubmit={add} className="flex flex-wrap items-end gap-3">
        <label className="flex flex-col gap-1 text-sm sm:w-56">
          <span className="font-medium">Documento</span>
          <Select name="kind">
            {settings.kinds.map((k) => (
              <option key={k.value} value={k.value}>
                {k.label}
              </option>
            ))}
          </Select>
        </label>
        <label className="flex flex-col gap-1 text-sm sm:w-56">
          <span className="font-medium">De quem</span>
          <Select name="holder">
            {HOLDERS.map((h) => (
              <option key={h.value} value={h.value}>
                {h.label}
              </option>
            ))}
          </Select>
        </label>
        <label className="flex flex-col gap-1 text-sm sm:w-56">
          <span className="font-medium">Curso</span>
          <Select name="program_id">
            <option value="">Todos os cursos</option>
            {programs.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </Select>
        </label>
        <Button type="submit" loading={pending}>
          <Plus aria-hidden="true" />
          Exigir documento
        </Button>
      </form>
      {removing ? (
        <ConfirmDialog
          open
          onOpenChange={(value) => {
            if (!value) setRemoving(null);
            setError(null);
          }}
          title={`Deixar de exigir ${removing.kind_label}?`}
          consequence={
            error
              ? error.detail
              : "As matrículas pendentes deixam de depender deste documento. As já efetivadas não mudam."
          }
          confirmLabel="Deixar de exigir"
          destructive
          loading={pending}
          onConfirm={async () => {
            const result = await run(() =>
              bff("DELETE", `enrollment/document-requirements/${removing.id}`),
            );
            if (result.ok) setRemoving(null);
          }}
        />
      ) : null}
    </div>
  );
}

/** Modelo de contrato: texto da instituição com campos preenchidos pelo cadastro (RF-MAT-006). */
export function ContractTemplateForm({ template }: { template: S["ContractTemplate"] }) {
  const { run, pending, error } = useAction();
  const [title, setTitle] = useState(template.title);
  const [body, setBody] = useState(template.body);
  const [published, setPublished] = useState(false);
  const area = useRef<HTMLTextAreaElement>(null);
  const changed = title !== template.title || body !== template.body;

  function insert(field: string) {
    const text = `{{${field}}}`;
    const at = area.current?.selectionStart ?? body.length;
    const end = area.current?.selectionEnd ?? at;
    setBody(body.slice(0, at) + text + body.slice(end));
    setPublished(false);
    area.current?.focus();
  }

  async function publish(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const result = await run(() => bff("POST", "enrollment/contract-template", { title, body }));
    setPublished(result.ok);
  }

  return (
    <form onSubmit={publish} className="flex flex-col gap-4" noValidate>
      <InlineAlert tone="info" title="O texto é da instituição">
        O ALVORVIA não fornece cláusulas prontas. Publique apenas o texto aprovado pelo jurídico da
        escola.
      </InlineAlert>
      {error ? (
        <InlineAlert tone="danger" title="Não foi possível publicar">
          {error.detail}
        </InlineAlert>
      ) : null}
      {published && !changed ? (
        <InlineAlert tone="success" title="Modelo publicado">
          Os próximos contratos usam a versão {template.version}.
        </InlineAlert>
      ) : null}
      <p className="text-text-muted text-sm">
        {template.version > 0
          ? `Versão ${template.version} em uso, publicada em ${formatDateTime(template.published_at)}. Publicar cria outra versão; contratos já gerados não mudam.`
          : "Nenhum modelo publicado. Sem modelo, não é possível gerar contratos."}
      </p>
      <Field id="contract-title" label="Título" error={error?.fieldErrors["title"]}>
        {(control) => (
          <Input
            {...control}
            value={title}
            maxLength={150}
            onChange={(e) => setTitle(e.target.value)}
          />
        )}
      </Field>
      <Field
        id="contract-body"
        label="Texto do contrato"
        hint="Inicie a linha com “# ” para um título de cláusula. Deixe uma linha em branco entre parágrafos."
        error={error?.fieldErrors["body"]}
      >
        {(control) => (
          <textarea
            {...control}
            ref={area}
            value={body}
            rows={16}
            maxLength={100000}
            onChange={(e) => setBody(e.target.value)}
            className="border-outline text-text aria-[invalid=true]:border-danger w-full rounded-lg border bg-transparent px-4 py-3 text-base"
          />
        )}
      </Field>
      <fieldset>
        <legend className="mb-2 text-sm font-medium">Inserir campo do cadastro</legend>
        <div className="flex flex-wrap gap-2">
          {template.fields_available.map((f) => (
            <button
              key={f.value}
              type="button"
              onClick={() => insert(f.value)}
              className="border-border hover:bg-surface-muted min-h-8 rounded-md border px-2 py-1 text-xs"
            >
              {f.label}
            </button>
          ))}
        </div>
      </fieldset>
      <div>
        <Button
          type="submit"
          loading={pending}
          disabled={!changed || !title.trim() || !body.trim()}
        >
          Publicar nova versão
        </Button>
      </div>
    </form>
  );
}
