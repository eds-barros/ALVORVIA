"use client";

import { Download, FileSignature, FileText, FileUp, RefreshCw } from "lucide-react";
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
import { contractStatus, isCurrentContract } from "@/lib/enrollment";
import { formatDateTime } from "@/lib/format";
import { ACCEPTED_FILES, browserDownloadUrl, MAX_UPLOAD_MB, uploadForm } from "@/lib/people";

type Contract = components["schemas"]["Contract"];
type Requirements = components["schemas"]["Requirements"];
type DownloadInfo = components["schemas"]["ContractDownload"];

export interface ContractPanelProps {
  enrollmentId: string;
  requirements: Requirements;
  editable: boolean;
  canDownload: boolean;
}

/** Para onde vai o contrato eletrônico, conferido antes do envio. */
function Recipient({ signer }: { signer: NonNullable<Requirements["signer"]> }) {
  const link = (
    <Link
      href={`/app/pessoas/${signer.person_id}?aba=contatos`}
      className="text-link font-medium underline-offset-4 hover:underline"
    >
      {signer.email ? "Trocar e-mail" : "Cadastrar e-mail"}
    </Link>
  );
  return signer.email ? (
    <p className="text-sm">
      O contrato eletrônico será enviado para <strong className="break-all">{signer.email}</strong>{" "}
      ({signer.name}). {link}
    </p>
  ) : (
    <p className="text-sm">
      {signer.name} não tem e-mail cadastrado, necessário para a assinatura eletrônica. {link}
    </p>
  );
}

/** Contrato da matrícula (HU-MAT-003): gerar, enviar para assinatura ou registrar em papel. */
export function ContractPanel({
  enrollmentId,
  requirements: req,
  editable,
  canDownload,
}: ContractPanelProps) {
  const { run, pending, error, setError } = useAction();
  const [cancelling, setCancelling] = useState<Contract | null>(null);
  const [reason, setReason] = useState("");
  const current = req.contracts.find((c) => isCurrentContract(c.status));

  const create = (electronic: boolean) =>
    run(() => bff("POST", `enrollment/enrollments/${enrollmentId}/contract`, { electronic }));

  async function open(contract: Contract) {
    const result = await run(
      () => bff<DownloadInfo>("POST", `enrollment/contracts/${contract.id}/download`),
      { refresh: false },
    );
    if (result.ok) window.open(browserDownloadUrl(result.data.url), "_blank", "noopener");
  }

  function attach(contract: Contract, file: File) {
    const form = new FormData();
    form.set("file", file);
    void run(() => uploadForm("POST", `enrollment/contracts/${contract.id}/sign-on-paper`, form));
  }

  return (
    <div className="flex flex-col gap-4">
      {error && !cancelling ? (
        <InlineAlert tone="danger" title="Não foi possível concluir">
          {error.detail}
        </InlineAlert>
      ) : null}
      {req.contract_required ? null : (
        <p className="text-text-muted text-sm">
          A unidade não exige contrato assinado para efetivar a matrícula.
        </p>
      )}

      {editable && !current ? (
        req.has_template ? (
          <div className="flex flex-col gap-2">
            {req.electronic_available && req.signer ? <Recipient signer={req.signer} /> : null}
            <div className="flex flex-wrap gap-2">
              {req.electronic_available ? (
                <Button
                  loading={pending}
                  disabled={!req.signer?.email}
                  onClick={() => void create(true)}
                >
                  <FileSignature aria-hidden="true" />
                  Enviar para assinatura eletrônica
                </Button>
              ) : null}
              <Button variant="secondary" disabled={pending} onClick={() => void create(false)}>
                <FileText aria-hidden="true" />
                Gerar para assinar em papel
              </Button>
            </div>
            {req.electronic_available ? null : (
              <p className="text-text-muted text-sm">
                A assinatura eletrônica ainda não está configurada para a instituição.
              </p>
            )}
          </div>
        ) : (
          <InlineAlert tone="warning" title="Modelo de contrato não publicado">
            A Direção precisa publicar o modelo em Matrículas, Exigências e contrato.
          </InlineAlert>
        )
      ) : null}

      {req.contracts.length > 0 ? (
        <ul aria-label="Contratos" className="divide-border flex flex-col divide-y">
          {req.contracts.map((c) => {
            const st = contractStatus(c.status);
            const waitingPaper = !c.is_electronic && c.status === "sent";
            return (
              <li key={c.id} className="flex flex-col gap-2 py-3 text-sm">
                <div className="flex flex-wrap items-center gap-3">
                  <span className="min-w-48 flex-1">
                    <span className="font-medium">
                      {c.is_electronic ? "Assinatura eletrônica" : "Assinatura em papel"}
                    </span>
                    <span className="text-text-muted block text-xs">
                      Gerado em {formatDateTime(c.created_at)} · modelo v{c.template_version}
                      {c.signed_at ? ` · assinado em ${formatDateTime(c.signed_at)}` : ""}
                      {c.status === "sent" && c.expires_at
                        ? ` · prazo até ${formatDateTime(c.expires_at)}`
                        : ""}
                    </span>
                    {c.cancel_reason ? (
                      <span className="text-text-muted block text-xs">
                        Motivo: {c.cancel_reason}
                      </span>
                    ) : null}
                  </span>
                  <StatusBadge tone={st.tone}>{st.label}</StatusBadge>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  {canDownload ? (
                    <Button variant="secondary" disabled={pending} onClick={() => void open(c)}>
                      <Download aria-hidden="true" />
                      Abrir PDF
                    </Button>
                  ) : null}
                  {editable && waitingPaper ? (
                    <label className="border-border hover:bg-surface-muted focus-within:outline-focus inline-flex h-10 cursor-pointer items-center gap-2 rounded-full border px-4 font-medium focus-within:outline-2">
                      <FileUp className="size-4" aria-hidden="true" />
                      Anexar contrato assinado
                      <input
                        type="file"
                        accept={ACCEPTED_FILES}
                        className="sr-only"
                        disabled={pending}
                        onChange={(e) => {
                          const file = e.target.files?.[0];
                          if (file) attach(c, file);
                          e.target.value = "";
                        }}
                      />
                    </label>
                  ) : null}
                  {editable && c.status === "failed" ? (
                    <Button
                      disabled={pending}
                      onClick={() =>
                        void run(() => bff("POST", `enrollment/contracts/${c.id}/resend`))
                      }
                    >
                      <RefreshCw aria-hidden="true" />
                      Reenviar
                    </Button>
                  ) : null}
                  {editable && isCurrentContract(c.status) ? (
                    <Button
                      variant="ghost"
                      onClick={() => {
                        setReason("");
                        setError(null);
                        setCancelling(c);
                      }}
                    >
                      Cancelar contrato
                    </Button>
                  ) : null}
                </div>
                {editable && waitingPaper ? (
                  <p className="text-text-muted text-xs">
                    Imprima, colha a assinatura e anexe o arquivo digitalizado (PDF ou imagem, até{" "}
                    {MAX_UPLOAD_MB} MB).
                  </p>
                ) : null}
                {editable && req.can_simulate && c.is_electronic && c.status === "sent" ? (
                  <div className="border-border flex flex-wrap items-center gap-2 rounded-md border border-dashed p-3">
                    <span className="text-text-muted text-xs">
                      Provedor simulado: nenhum e-mail é enviado.
                    </span>
                    {[false, true].map((refuse) => (
                      <Button
                        key={String(refuse)}
                        variant="secondary"
                        disabled={pending}
                        onClick={() =>
                          void run(() =>
                            bff("POST", `enrollment/contracts/${c.id}/simulate`, { refuse }),
                          )
                        }
                      >
                        {refuse ? "Simular recusa" : "Simular assinatura"}
                      </Button>
                    ))}
                  </div>
                ) : null}
              </li>
            );
          })}
        </ul>
      ) : editable ? null : (
        <p className="text-text-muted text-sm">Nenhum contrato gerado.</p>
      )}

      {cancelling ? (
        <ConfirmDialog
          open
          onOpenChange={(value) => {
            if (!value) setCancelling(null);
            setError(null);
          }}
          title="Cancelar o contrato?"
          consequence={
            error
              ? error.detail
              : "O contrato deixa de valer para esta matrícula e será preciso gerar outro. O arquivo continua no histórico."
          }
          confirmLabel="Cancelar contrato"
          cancelLabel="Voltar"
          destructive
          loading={pending}
          confirmDisabled={!reason.trim()}
          onConfirm={async () => {
            const result = await run(() =>
              bff("POST", `enrollment/contracts/${cancelling.id}/cancel`, { reason }),
            );
            if (result.ok) setCancelling(null);
          }}
        >
          <label className="mt-3 flex flex-col gap-1 text-sm">
            <span className="font-medium">Motivo</span>
            <Input value={reason} onChange={(e) => setReason(e.target.value)} maxLength={1000} />
          </label>
        </ConfirmDialog>
      ) : null}
    </div>
  );
}
