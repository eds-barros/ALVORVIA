"use client";

import Link from "next/link";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { StatusBadge } from "@/components/ui/status-badge";
import type { components } from "@/lib/api/schema";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { documentStatus } from "@/lib/enrollment";

type DocumentStatus = components["schemas"]["DocumentStatus"];

export interface DocumentsChecklistProps {
  enrollmentId: string;
  documents: DocumentStatus[];
  required: boolean;
  canWaive: boolean;
  canOpenPerson: boolean;
}

/** Documentos exigidos (RN-MAT-006): a conferência é a do cadastro da pessoa. */
export function DocumentsChecklist(props: DocumentsChecklistProps) {
  const { run, pending, error, setError } = useAction();
  const [waiving, setWaiving] = useState<DocumentStatus | null>(null);
  const [reason, setReason] = useState("");
  const path = (d: DocumentStatus) =>
    `enrollment/enrollments/${props.enrollmentId}/requirements/${d.requirement_id}/waiver`;

  if (props.documents.length === 0) {
    return <p className="text-text-muted text-sm">Nenhum documento é exigido para este curso.</p>;
  }
  return (
    <div className="flex flex-col gap-3">
      {props.required ? null : (
        <p className="text-text-muted text-sm">
          A unidade não exige documentos conferidos para efetivar; a lista é informativa.
        </p>
      )}
      {error && !waiving ? (
        <InlineAlert tone="danger" title="Não foi possível concluir">
          {error.detail}
        </InlineAlert>
      ) : null}
      <ul aria-label="Documentos exigidos" className="divide-border flex flex-col divide-y">
        {props.documents.map((d) => {
          const st = documentStatus(d.status);
          const met = d.status === "verified" || d.status === "waived";
          return (
            <li key={d.requirement_id} className="flex flex-wrap items-center gap-3 py-2 text-sm">
              <span className="min-w-48 flex-1">
                <span className="font-medium">{d.kind_label}</span>
                <span className="text-text-muted block text-xs">{d.person_name}</span>
                {d.reason ? (
                  <span className="text-text-muted block text-xs">Justificativa: {d.reason}</span>
                ) : null}
              </span>
              <StatusBadge tone={st.tone}>{st.label}</StatusBadge>
              {!met && props.canOpenPerson ? (
                <Button asChild variant="secondary">
                  <Link
                    href={`/app/pessoas/${d.person_id}`}
                    aria-label={`Abrir cadastro de ${d.person_name}`}
                  >
                    Abrir cadastro
                  </Link>
                </Button>
              ) : null}
              {props.canWaive && !met ? (
                <Button
                  variant="ghost"
                  aria-label={`Dispensar ${d.kind_label}`}
                  onClick={() => {
                    setReason("");
                    setError(null);
                    setWaiving(d);
                  }}
                >
                  Dispensar
                </Button>
              ) : null}
              {props.canWaive && d.status === "waived" ? (
                <Button
                  variant="ghost"
                  aria-label={`Desfazer dispensa de ${d.kind_label}`}
                  disabled={pending}
                  onClick={() => void run(() => bff("DELETE", path(d)))}
                >
                  Desfazer dispensa
                </Button>
              ) : null}
            </li>
          );
        })}
      </ul>
      {waiving ? (
        <ConfirmDialog
          open
          onOpenChange={(open) => {
            if (!open) setWaiving(null);
            setError(null);
          }}
          title={`Dispensar ${waiving.kind_label}?`}
          consequence={
            error
              ? error.detail
              : "A matrícula poderá ser efetivada sem este documento. A justificativa fica na auditoria."
          }
          confirmLabel="Dispensar documento"
          loading={pending}
          confirmDisabled={reason.trim().length < 5}
          onConfirm={async () => {
            const result = await run(() => bff("POST", path(waiving), { reason }));
            if (result.ok) setWaiving(null);
          }}
        >
          <label className="mt-3 flex flex-col gap-1 text-sm">
            <span className="font-medium">Justificativa</span>
            <Input value={reason} onChange={(e) => setReason(e.target.value)} maxLength={1000} />
          </label>
        </ConfirmDialog>
      ) : null}
    </div>
  );
}
