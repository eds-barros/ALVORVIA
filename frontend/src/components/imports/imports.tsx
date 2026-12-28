"use client";

import { Ban, Download, FileSpreadsheet, Upload } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import type { components } from "@/lib/api/schema";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import {
  ACCEPTED_SHEETS,
  IMPORT_KINDS,
  importFileUrl,
  type ImportKind,
  MAX_IMPORT_MB,
  MAX_IMPORT_ROWS,
  readyRows,
} from "@/lib/imports";
import { uploadForm } from "@/lib/people";

type ImportJob = components["schemas"]["ImportJob"];

/** Links para baixar o modelo da planilha (F-09, passo 1). */
export function TemplateLinks({ kind = "students_guardians" }: { kind?: ImportKind }) {
  return (
    <span className="inline-flex flex-wrap gap-2">
      <Button variant="secondary" asChild>
        <a href={importFileUrl("template", "xlsx", kind)} download>
          <FileSpreadsheet aria-hidden="true" />
          Modelo XLSX
        </a>
      </Button>
      <Button variant="ghost" asChild>
        <a href={importFileUrl("template", "csv", kind)} download>
          <Download aria-hidden="true" />
          Modelo CSV
        </a>
      </Button>
    </span>
  );
}

/** Envio da planilha (T-180): lê, valida e abre o relatório do lote. */
export function ImportUploadForm({ kind = "students_guardians" }: { kind?: ImportKind }) {
  const router = useRouter();
  const { run, pending, error } = useAction();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const result = await run<ImportJob>(
      () => uploadForm("POST", "imports/jobs", new FormData(event.currentTarget)),
      { refresh: false },
    );
    if (result.ok) router.push(`/app/importacao/${result.data.id}`);
  }

  const fieldError = (name: string) => error?.fieldErrors[name];

  return (
    <form onSubmit={submit} className="flex flex-col gap-4" noValidate>
      <input type="hidden" name="kind" value={kind} />
      {error && !fieldError("file") && !fieldError("source_system") ? (
        <InlineAlert tone="danger" title="Não foi possível enviar a planilha">
          {error.detail}
        </InlineAlert>
      ) : null}
      <Field
        id="import-source"
        label="Sistema de origem"
        hint={
          kind === "students_guardians"
            ? "Nome do sistema de onde os dados vieram. Ele identifica os registros importados."
            : "Use o mesmo nome da importação de alunos, para achar cada um pelo identificador de lá."
        }
        error={fieldError("source_system")}
        className="sm:max-w-xl"
      >
        {(control) => <Input {...control} name="source_system" required maxLength={60} />}
      </Field>
      <div className="flex flex-col gap-1 text-sm">
        <label htmlFor="import-file" className="font-medium">
          Planilha
        </label>
        <input
          id="import-file"
          name="file"
          type="file"
          required
          accept={ACCEPTED_SHEETS}
          aria-describedby="import-file-hint"
          aria-invalid={fieldError("file") ? true : undefined}
          className="file:bg-secondary-container file:text-on-secondary-container text-sm file:mr-3 file:rounded-full file:border-0 file:px-4 file:py-2"
        />
        <span id="import-file-hint" className="text-text-muted text-xs">
          CSV ou XLSX no formato do modelo, até {MAX_IMPORT_MB} MB e {MAX_IMPORT_ROWS} linhas. Nada
          é gravado antes da sua confirmação.
        </span>
        {fieldError("file") ? (
          <span className="text-danger text-xs" role="alert">
            {fieldError("file")}
          </span>
        ) : null}
      </div>
      <div>
        <Button type="submit" loading={pending}>
          <Upload aria-hidden="true" />
          Enviar e validar
        </Button>
      </div>
    </form>
  );
}

/** Confirmação e cancelamento do lote validado (T-181). */
export function ImportJobActions({ job }: { job: ImportJob }) {
  const [target, setTarget] = useState<"confirm" | "cancel" | null>(null);
  const { run, pending, error, setError } = useAction();
  const ready = readyRows(job);
  const kind = IMPORT_KINDS[job.kind];

  async function submit() {
    const result = await run(() => bff("POST", `imports/jobs/${job.id}/${target}`));
    if (result.ok) setTarget(null);
  }

  if (job.status !== "validated") return null;
  return (
    <span className="inline-flex flex-wrap gap-2">
      <Button variant="secondary" onClick={() => setTarget("cancel")}>
        <Ban aria-hidden="true" />
        Cancelar lote
      </Button>
      <Button onClick={() => setTarget("confirm")} disabled={ready === 0}>
        <Upload aria-hidden="true" />
        Importar {ready} linha(s)
      </Button>
      {target ? (
        <ConfirmDialog
          open
          onOpenChange={(value) => {
            if (!value) setTarget(null);
            setError(null);
          }}
          title={target === "confirm" ? "Importar as linhas válidas?" : "Cancelar o lote?"}
          consequence={
            error
              ? error.detail
              : target === "confirm"
                ? `${kind.confirm(ready)} ${job.invalid_rows} linha(s) rejeitada(s) ficam de fora. ${kind.irreversible}`
                : "O lote é descartado e o conteúdo das linhas é apagado. Nada foi gravado."
          }
          confirmLabel={target === "confirm" ? "Importar" : "Cancelar lote"}
          cancelLabel="Voltar"
          destructive={target === "cancel"}
          loading={pending}
          onConfirm={submit}
        />
      ) : null}
    </span>
  );
}

/** Enquanto o lote é gravado, recarrega a página a cada poucos segundos. */
export function ImportProgress({ intervalMs = 3000 }: { intervalMs?: number }) {
  const router = useRouter();
  useEffect(() => {
    const timer = window.setInterval(() => router.refresh(), intervalMs);
    return () => window.clearInterval(timer);
  }, [router, intervalMs]);
  return (
    <InlineAlert tone="info" title="Importação em andamento">
      As linhas estão sendo gravadas. Esta página se atualiza sozinha.
    </InlineAlert>
  );
}
