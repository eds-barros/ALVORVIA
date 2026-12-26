"use client";

import { FileText, Play, Send, ShieldOff, XCircle } from "lucide-react";
import { useState } from "react";

import { TEXTAREA } from "@/components/curriculum/catalog";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { blockerLabel, hasReport, type RequestDetail } from "@/lib/privacy";

type Dialog = "answer" | "reject" | "erase";

const DIALOGS: Record<
  Dialog,
  {
    title: string;
    consequence: string;
    confirm: string;
    field: string;
    label: string;
    hint: string;
    max: number;
  }
> = {
  answer: {
    title: "Responder ao titular",
    consequence: "O pedido é encerrado e a resposta não pode ser alterada.",
    confirm: "Enviar resposta",
    field: "resolution",
    label: "Resposta",
    hint: "O titular lê este texto no portal.",
    max: 4000,
  },
  reject: {
    title: "Recusar o pedido",
    consequence: "O pedido é encerrado e os arquivos gerados são eliminados.",
    confirm: "Recusar pedido",
    field: "resolution",
    label: "Motivo da recusa",
    hint: "O titular lê este texto no portal.",
    max: 4000,
  },
  erase: {
    title: "Eliminar os dados",
    consequence:
      "Os dados são eliminados em todos os módulos e a pessoa sai das listas e da busca. Não é possível desfazer.",
    confirm: "Eliminar definitivamente",
    field: "reason",
    label: "Decisão",
    hint: "Fica no histórico do pedido. O titular não vê este texto.",
    max: 300,
  },
};

/** Atendimento do pedido: relatório ou eliminação e, depois, a resposta. */
export function RequestActions({ request }: { request: RequestDetail }) {
  const { run, pending, error, setError } = useAction();
  const [dialog, setDialog] = useState<Dialog | null>(null);
  const [value, setValue] = useState("");
  const base = `privacy/requests/${request.id}`;
  const erased = request.erased_at !== null;
  const erasing = request.kind === "erasure" && !erased;
  const report = hasReport(request.kind);
  const canAnswer = (!report || request.has_report) && !erasing;
  const config = dialog ? DIALOGS[dialog] : null;

  function open(next: Dialog | null) {
    setDialog(next);
    setValue("");
    setError(null);
  }

  async function confirm() {
    if (!dialog || !config) return;
    const result = await run(() => bff("POST", `${base}/${dialog}`, { [config.field]: value }));
    if (result.ok) open(null);
  }

  const fieldError = config ? error?.fieldErrors[config.field] : undefined;

  return (
    <div className="flex flex-col gap-3">
      {error && !dialog ? (
        <InlineAlert tone="danger" title="Não foi possível concluir">
          {error.detail}
        </InlineAlert>
      ) : null}
      <div className="flex flex-wrap gap-2">
        {request.status === "open" ? (
          <Button
            variant="secondary"
            disabled={pending}
            onClick={() => void run(() => bff("POST", `${base}/start`))}
          >
            <Play aria-hidden="true" />
            Iniciar atendimento
          </Button>
        ) : null}
        {report ? (
          <Button
            variant={request.has_report ? "secondary" : "primary"}
            loading={pending && !dialog}
            disabled={!request.requester_is_entitled || !request.subject_exists}
            onClick={() => void run(() => bff("POST", `${base}/report`))}
          >
            <FileText aria-hidden="true" />
            {request.has_report ? "Gerar de novo" : "Gerar relatório"}
          </Button>
        ) : null}
        {erasing ? (
          <Button
            variant="danger"
            disabled={pending || request.blockers.length > 0 || !request.requester_is_entitled}
            onClick={() => open("erase")}
          >
            <ShieldOff aria-hidden="true" />
            Eliminar os dados
          </Button>
        ) : null}
        <Button
          variant={canAnswer ? "primary" : "secondary"}
          disabled={pending || !canAnswer}
          onClick={() => open("answer")}
        >
          <Send aria-hidden="true" />
          Responder
        </Button>
        {!erased ? (
          <Button variant="ghost" disabled={pending} onClick={() => open("reject")}>
            <XCircle aria-hidden="true" />
            Recusar
          </Button>
        ) : null}
      </div>
      {!canAnswer ? (
        <p className="text-text-muted text-sm">
          {erasing
            ? "Elimine os dados antes de responder, ou recuse o pedido."
            : "Gere o relatório e confira o conteúdo antes de responder."}
        </p>
      ) : null}
      {config ? (
        <ConfirmDialog
          open
          onOpenChange={(value) => (value ? undefined : open(null))}
          title={config.title}
          consequence={config.consequence}
          confirmLabel={config.confirm}
          destructive={dialog !== "answer"}
          loading={pending}
          confirmDisabled={value.trim() === ""}
          onConfirm={() => void confirm()}
        >
          {error && !fieldError ? (
            <InlineAlert tone="danger" title="Não foi possível concluir">
              {error.code === "person_has_active_links"
                ? "Surgiu um impedimento. Feche esta janela e atualize a página."
                : error.detail}
            </InlineAlert>
          ) : null}
          <Field
            id="privacy-text"
            label={config.label}
            hint={config.hint}
            {...(fieldError ? { error: fieldError } : {})}
          >
            {(control) => (
              <textarea
                {...control}
                rows={5}
                maxLength={config.max}
                value={value}
                className={TEXTAREA}
                onChange={(e) => setValue(e.target.value)}
              />
            )}
          </Field>
        </ConfirmDialog>
      ) : null}
    </div>
  );
}

/** O que impede a eliminação e o que será mantido. */
export function ErasureReview({ request }: { request: RequestDetail }) {
  if (request.erasure)
    return (
      <div className="grid gap-4 sm:grid-cols-2">
        <DataList title="Eliminado" items={request.erasure.removed} />
        <DataList title="Mantido" items={request.erasure.kept} />
      </div>
    );
  return (
    <div className="flex flex-col gap-4">
      {request.blockers.length > 0 ? (
        <InlineAlert tone="warning" title="A eliminação ainda não é possível">
          <ul className="list-disc pl-5">
            {request.blockers.map((code) => (
              <li key={code}>{blockerLabel(code)}</li>
            ))}
          </ul>
        </InlineAlert>
      ) : null}
      <DataList
        title={
          request.retentions.length > 0
            ? "Será mantido, com o nome, o nascimento e o CPF"
            : "Será mantido"
        }
        items={request.retentions}
        empty="Só o protocolo, os consentimentos e a trilha de auditoria."
      />
    </div>
  );
}

function DataList({
  title,
  items,
  empty = "Nada.",
}: {
  title: string;
  items: readonly string[];
  empty?: string;
}) {
  return (
    <div>
      <h3 className="text-sm font-semibold">{title}</h3>
      {items.length > 0 ? (
        <ul className="mt-1 list-disc pl-5 text-sm">
          {items.map((item) => (
            <li key={item}>{item}</li>
          ))}
        </ul>
      ) : (
        <p className="text-text-muted mt-1 text-sm">{empty}</p>
      )}
    </div>
  );
}
