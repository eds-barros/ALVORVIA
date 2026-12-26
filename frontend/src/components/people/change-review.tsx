"use client";

import { Check, Download, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState } from "react";

import { TEXTAREA } from "@/components/curriculum/catalog";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import type { components } from "@/lib/api/schema";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { CHANGES, type ChangeDetail } from "@/lib/my-data";
import { browserDownloadUrl, DOCUMENT_KINDS, labelOf } from "@/lib/people";

/** Abre o comprovante enviado com o pedido. */
export function ProofButton({ document }: { document: NonNullable<ChangeDetail["document"]> }) {
  const { run, pending, error } = useAction();
  return (
    <div className="flex flex-col items-start gap-1">
      <Button
        variant="secondary"
        loading={pending}
        onClick={async () => {
          const result = await run<components["schemas"]["Download"]>(
            () =>
              bff("POST", `people/documents/${document.id}/download`, {
                version_id: null,
                reason: "",
              }),
            { refresh: false },
          );
          if (result.ok) window.open(browserDownloadUrl(result.data.url), "_blank", "noopener");
        }}
      >
        <Download aria-hidden="true" />
        Abrir {labelOf(DOCUMENT_KINDS, document.kind)}
      </Button>
      {error ? (
        <p role="alert" className="text-danger text-sm">
          {error.detail}
        </p>
      ) : null}
    </div>
  );
}

/** Decisão da Secretaria: aprovar aplica na ficha; recusar exige o motivo, que a família lê. */
export function ChangeActions({ request }: { request: ChangeDetail }) {
  const router = useRouter();
  const { run, pending, error, setError } = useAction();
  const [rejecting, setRejecting] = useState(false);
  const [reason, setReason] = useState("");
  const base = `people/change-requests/${request.id}`;
  const reasonError = error?.fieldErrors["reason"];
  const duplicated = error?.code === "person_cpf_exists";

  async function approve() {
    const result = await run(() => bff("POST", `${base}/approve`), { refresh: false });
    if (result.ok) router.push(CHANGES);
  }

  async function reject() {
    const result = await run(() => bff("POST", `${base}/reject`, { reason }), { refresh: false });
    if (result.ok) router.push(CHANGES);
  }

  return (
    <div className="flex flex-col gap-3">
      {error && !rejecting ? (
        <InlineAlert
          tone="danger"
          title={duplicated ? "Outra pessoa já tem este CPF" : "Não foi possível aprovar"}
        >
          {duplicated
            ? "Procure o CPF em Pessoas. Se for a mesma pessoa cadastrada duas vezes, recuse e corrija o cadastro."
            : error.detail}
        </InlineAlert>
      ) : null}
      <div className="flex flex-wrap gap-2">
        <Button loading={pending && !rejecting} onClick={() => void approve()}>
          <Check aria-hidden="true" />
          Aprovar e atualizar
        </Button>
        <Button
          variant="secondary"
          disabled={pending}
          onClick={() => {
            setError(null);
            setRejecting(true);
          }}
        >
          <X aria-hidden="true" />
          Recusar
        </Button>
      </div>
      <ConfirmDialog
        open={rejecting}
        onOpenChange={(open) => {
          setRejecting(open);
          setError(null);
        }}
        title="Recusar a alteração"
        consequence="A ficha continua como está, e quem pediu é avisado."
        confirmLabel="Recusar alteração"
        destructive
        loading={pending}
        onConfirm={() => void reject()}
      >
        {error && !reasonError ? (
          <InlineAlert tone="danger" title="Não foi possível recusar">
            {error.detail}
          </InlineAlert>
        ) : null}
        <Field
          id="change-reason"
          label="Motivo"
          hint="A família lê este texto no portal."
          {...(reasonError ? { error: reasonError } : {})}
        >
          {(control) => (
            <textarea
              {...control}
              rows={3}
              maxLength={500}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              className={TEXTAREA}
            />
          )}
        </Field>
      </ConfirmDialog>
    </div>
  );
}
