"use client";

import { CheckCircle2, Download, FileUp, History, Trash2, XCircle } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import {
  ConfirmDialog,
  Dialog,
  DialogContent,
  DialogDescription,
  DialogTitle,
} from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { StatusBadge, type StatusTone } from "@/components/ui/status-badge";
import { Table, TBody, Td, Th, THead } from "@/components/ui/table";
import type { components } from "@/lib/api/schema";
import { bff, redirectToLogin, type BffError, type BffResult } from "@/lib/client/bff";
import { formatDate, formatDateTime } from "@/lib/format";
import {
  ACCEPTED_FILES,
  browserDownloadUrl,
  DOCUMENT_KINDS,
  formatBytes,
  labelOf,
  MAX_UPLOAD_MB,
  uploadForm,
} from "@/lib/people";

type PersonDocument = components["schemas"]["PersonDocument"];
type DocumentVersion = components["schemas"]["DocumentVersion"];
type DownloadInfo = components["schemas"]["Download"];

const STATUS: Record<string, { tone: StatusTone; label: string }> = {
  pending: { tone: "warning", label: "Pendente de conferência" },
  verified: { tone: "success", label: "Conferido" },
  rejected: { tone: "danger", label: "Rejeitado" },
};

export interface DocumentsPanelProps {
  personId: string;
  documents: PersonDocument[];
  canUpload: boolean;
  canReview: boolean;
  /** Laudos só aparecem para quem tem acesso à saúde; anexá-los exige a edição de saúde. */
  canUploadMedical: boolean;
  canReadMedicalWithoutReason: boolean;
}

function errorText(error: BffError): string {
  const fields = Object.values(error.fieldErrors);
  return fields.length ? fields.join(" · ") : error.detail;
}

/** Documentos digitalizados (HU-CAD-006): tipo, validade, versões, conferência e link temporário. */
export function DocumentsPanel(props: DocumentsPanelProps) {
  const router = useRouter();
  const [error, setError] = useState<BffError | null>(null);
  const [pending, setPending] = useState(false);
  const [versionsOf, setVersionsOf] = useState<PersonDocument | null>(null);
  const [versions, setVersions] = useState<DocumentVersion[]>([]);
  const [rejecting, setRejecting] = useState<PersonDocument | null>(null);
  const [removing, setRemoving] = useState<PersonDocument | null>(null);
  const [askReason, setAskReason] = useState<{ item: PersonDocument; versionId?: string } | null>(
    null,
  );

  async function call<T>(promise: Promise<BffResult<T>>, refresh = true): Promise<BffResult<T>> {
    setPending(true);
    setError(null);
    const result = await promise;
    setPending(false);
    if (result.ok) {
      if (refresh) router.refresh();
    } else if (result.error.status === 401) {
      redirectToLogin();
    } else {
      setError(result.error);
    }
    return result;
  }

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const result = await call(
      uploadForm("POST", `people/${props.personId}/documents`, new FormData(form)),
    );
    if (result.ok) form.reset();
  }

  async function newVersion(item: PersonDocument, file: File) {
    const form = new FormData();
    form.set("file", file);
    await call(uploadForm("POST", `people/documents/${item.id}/versions`, form));
  }

  async function open(item: PersonDocument, versionId?: string, reason = "") {
    if (item.kind === "medical_report" && !props.canReadMedicalWithoutReason && !reason) {
      setAskReason({ item, versionId });
      return;
    }
    const result = await call(
      bff<DownloadInfo>("POST", `people/documents/${item.id}/download`, {
        version_id: versionId ?? null,
        reason,
      }),
      false,
    );
    if (result.ok) {
      setAskReason(null);
      window.open(browserDownloadUrl(result.data.url), "_blank", "noopener");
    }
  }

  async function showVersions(item: PersonDocument) {
    const result = await call(
      bff<DocumentVersion[]>("GET", `people/documents/${item.id}/versions`),
      false,
    );
    if (result.ok) {
      setVersions(result.data);
      setVersionsOf(item);
    }
  }

  const kinds = DOCUMENT_KINDS.filter(
    (k) => k.value !== "medical_report" || props.canUploadMedical,
  );
  const canUploadAny = props.canUpload || props.canUploadMedical;

  return (
    <div className="flex flex-col gap-6">
      {error ? (
        <InlineAlert tone="danger" title="Não foi possível concluir">
          {errorText(error)}
        </InlineAlert>
      ) : null}

      {canUploadAny ? (
        <form
          onSubmit={upload}
          noValidate
          className="border-border bg-surface grid gap-3 rounded-md border p-4 sm:grid-cols-4"
        >
          <h3 className="text-sm font-semibold sm:col-span-4">Anexar documento</h3>
          <label className="flex flex-col gap-1 text-sm">
            <span className="font-medium">Tipo</span>
            <Select name="kind" defaultValue={props.canUpload ? "rg" : "medical_report"}>
              {kinds
                .filter((k) => props.canUpload || k.value === "medical_report")
                .map((o) => (
                  <option key={o.value} value={o.value}>
                    {o.label}
                  </option>
                ))}
            </Select>
          </label>
          <label className="flex flex-col gap-1 text-sm">
            <span className="font-medium">Número (opcional)</span>
            <Input name="number" maxLength={40} />
          </label>
          <label className="flex flex-col gap-1 text-sm">
            <span className="font-medium">Emissão (opcional)</span>
            <Input name="issued_on" type="date" />
          </label>
          <label className="flex flex-col gap-1 text-sm">
            <span className="font-medium">Validade (opcional)</span>
            <Input name="expires_on" type="date" />
          </label>
          <label className="flex flex-col gap-1 text-sm sm:col-span-3">
            <span className="font-medium">Arquivo</span>
            <input
              name="file"
              type="file"
              required
              accept={ACCEPTED_FILES}
              className="file:bg-secondary-container file:text-on-secondary-container text-sm file:mr-3 file:rounded-full file:border-0 file:px-4 file:py-2"
            />
            <span className="text-text-muted text-xs">
              PDF, JPEG, PNG ou WEBP, até {MAX_UPLOAD_MB} MB. O arquivo é verificado antes de ficar
              disponível.
            </span>
          </label>
          <div className="self-end">
            <Button type="submit" loading={pending}>
              <FileUp aria-hidden="true" />
              Enviar
            </Button>
          </div>
        </form>
      ) : null}

      {props.documents.length === 0 ? (
        <EmptyState
          title="Nenhum documento anexado"
          description="Os documentos enviados aparecem aqui."
        />
      ) : (
        <Table caption="Documentos da pessoa">
          <THead>
            <tr>
              <Th>Documento</Th>
              <Th>Validade</Th>
              <Th>Conferência</Th>
              <Th>Arquivo</Th>
              <Th>Ações</Th>
            </tr>
          </THead>
          <TBody>
            {props.documents.map((item) => {
              const version = item.current_version;
              const status = STATUS[item.status] ?? {
                tone: "neutral" as const,
                label: item.status,
              };
              const editable =
                item.kind === "medical_report" ? props.canUploadMedical : props.canUpload;
              return (
                <tr key={item.id}>
                  <Td>
                    <span className="font-medium">{labelOf(DOCUMENT_KINDS, item.kind)}</span>
                    {item.number ? (
                      <span className="text-text-muted block text-xs">{item.number}</span>
                    ) : null}
                  </Td>
                  <Td>
                    {item.expires_on ? (
                      <StatusBadge tone={item.is_expired ? "danger" : "neutral"}>
                        {item.is_expired
                          ? `Vencido em ${formatDate(item.expires_on)}`
                          : formatDate(item.expires_on)}
                      </StatusBadge>
                    ) : (
                      "—"
                    )}
                  </Td>
                  <Td>
                    <StatusBadge tone={status.tone}>{status.label}</StatusBadge>
                    {item.rejection_reason ? (
                      <span className="text-text-muted block text-xs">{item.rejection_reason}</span>
                    ) : null}
                  </Td>
                  <Td>
                    {version ? (
                      <span className="text-xs">
                        v{version.version} · {formatBytes(version.size_bytes)}
                        {version.scan_status === "pending" ? " · em verificação" : ""}
                        {version.scan_status === "infected" ? " · bloqueado" : ""}
                      </span>
                    ) : (
                      "—"
                    )}
                  </Td>
                  <Td>
                    <div className="flex flex-wrap gap-1">
                      <Button
                        type="button"
                        variant="ghost"
                        aria-label={`Abrir ${labelOf(DOCUMENT_KINDS, item.kind)}`}
                        disabled={version?.scan_status !== "clean"}
                        onClick={() => void open(item)}
                      >
                        <Download aria-hidden="true" />
                      </Button>
                      <Button
                        type="button"
                        variant="ghost"
                        aria-label={`Versões de ${labelOf(DOCUMENT_KINDS, item.kind)}`}
                        onClick={() => void showVersions(item)}
                      >
                        <History aria-hidden="true" />
                      </Button>
                      {editable ? (
                        <label className="hover:bg-surface-muted inline-flex cursor-pointer items-center rounded-md px-2 text-sm">
                          <FileUp className="size-4" aria-hidden="true" />
                          <span className="sr-only">
                            Nova versão de {labelOf(DOCUMENT_KINDS, item.kind)}
                          </span>
                          <input
                            type="file"
                            accept={ACCEPTED_FILES}
                            className="sr-only"
                            onChange={(e) => {
                              const file = e.target.files?.[0];
                              if (file) void newVersion(item, file);
                              e.target.value = "";
                            }}
                          />
                        </label>
                      ) : null}
                      {props.canReview && item.status !== "verified" ? (
                        <Button
                          type="button"
                          variant="ghost"
                          aria-label={`Conferir ${labelOf(DOCUMENT_KINDS, item.kind)}`}
                          onClick={() =>
                            void call(
                              bff("POST", `people/documents/${item.id}/review`, { approve: true }),
                            )
                          }
                        >
                          <CheckCircle2 aria-hidden="true" />
                        </Button>
                      ) : null}
                      {props.canReview && item.status === "pending" ? (
                        <Button
                          type="button"
                          variant="ghost"
                          aria-label={`Rejeitar ${labelOf(DOCUMENT_KINDS, item.kind)}`}
                          onClick={() => setRejecting(item)}
                        >
                          <XCircle aria-hidden="true" />
                        </Button>
                      ) : null}
                      {editable ? (
                        <Button
                          type="button"
                          variant="ghost"
                          aria-label={`Excluir ${labelOf(DOCUMENT_KINDS, item.kind)}`}
                          onClick={() => setRemoving(item)}
                        >
                          <Trash2 aria-hidden="true" />
                        </Button>
                      ) : null}
                    </div>
                  </Td>
                </tr>
              );
            })}
          </TBody>
        </Table>
      )}

      <Dialog open={versionsOf !== null} onOpenChange={(o) => !o && setVersionsOf(null)}>
        <DialogContent>
          <DialogTitle>Versões</DialogTitle>
          <DialogDescription>
            As versões anteriores ficam preservadas no histórico.
          </DialogDescription>
          <ul className="flex flex-col gap-2 text-sm">
            {versions.map((v) => (
              <li key={v.id} className="flex items-center justify-between gap-2">
                <span>
                  v{v.version} · {v.original_filename} · {formatBytes(v.size_bytes)} ·{" "}
                  {formatDateTime(v.created_at)}
                </span>
                {versionsOf ? (
                  <Button
                    type="button"
                    variant="ghost"
                    aria-label={`Abrir versão ${v.version}`}
                    disabled={v.scan_status !== "clean"}
                    onClick={() => void open(versionsOf, v.id)}
                  >
                    <Download aria-hidden="true" />
                  </Button>
                ) : null}
              </li>
            ))}
          </ul>
        </DialogContent>
      </Dialog>

      <Dialog open={rejecting !== null} onOpenChange={(o) => !o && setRejecting(null)}>
        <DialogContent>
          <DialogTitle>Rejeitar documento</DialogTitle>
          <DialogDescription>
            O motivo fica visível para quem enviar a nova versão.
          </DialogDescription>
          <form
            className="flex flex-col gap-3"
            onSubmit={async (event) => {
              event.preventDefault();
              if (!rejecting) return;
              const reason = String(new FormData(event.currentTarget).get("reason") ?? "");
              const result = await call(
                bff("POST", `people/documents/${rejecting.id}/review`, { approve: false, reason }),
              );
              if (result.ok) setRejecting(null);
            }}
          >
            <label className="flex flex-col gap-1 text-sm">
              <span className="font-medium">Motivo</span>
              <Input name="reason" placeholder="Ex.: imagem ilegível" maxLength={300} />
            </label>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="secondary" onClick={() => setRejecting(null)}>
                Cancelar
              </Button>
              <Button type="submit" variant="danger" loading={pending}>
                Rejeitar
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      <Dialog open={askReason !== null} onOpenChange={(o) => !o && setAskReason(null)}>
        <DialogContent>
          <DialogTitle>Abrir laudo médico</DialogTitle>
          <DialogDescription>
            Laudo é dado sensível. Informe a justificativa; ela fica registrada na auditoria.
          </DialogDescription>
          <form
            className="flex flex-col gap-3"
            onSubmit={(event) => {
              event.preventDefault();
              if (!askReason) return;
              const reason = String(new FormData(event.currentTarget).get("reason") ?? "");
              void open(askReason.item, askReason.versionId, reason || " ");
            }}
          >
            <label className="flex flex-col gap-1 text-sm">
              <span className="font-medium">Justificativa</span>
              <Input
                name="reason"
                placeholder="Ex.: plano de atendimento educacional"
                maxLength={500}
              />
            </label>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="secondary" onClick={() => setAskReason(null)}>
                Cancelar
              </Button>
              <Button type="submit" loading={pending}>
                Abrir laudo
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      <ConfirmDialog
        open={removing !== null}
        onOpenChange={(o) => !o && setRemoving(null)}
        title="Excluir documento?"
        consequence="O documento sai da lista da pessoa. Os arquivos ficam guardados conforme a política de retenção."
        confirmLabel="Excluir documento"
        destructive
        loading={pending}
        onConfirm={async () => {
          if (!removing) return;
          const result = await call(bff("DELETE", `people/documents/${removing.id}`));
          if (result.ok) setRemoving(null);
        }}
      />
    </div>
  );
}
