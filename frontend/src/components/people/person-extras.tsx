"use client";

import { Camera, ShieldOff, UserRound } from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import type { components } from "@/lib/api/schema";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { ACCEPTED_IMAGES, browserDownloadUrl, uploadForm } from "@/lib/people";
import { blockerLabel } from "@/lib/privacy";

type DownloadInfo = components["schemas"]["Download"];

/** Foto da pessoa: carregada por URL temporária; troca vira nova versão do documento. */
export function PersonPhoto({
  personId,
  hasPhoto,
  name,
  canEdit,
}: {
  personId: string;
  hasPhoto: boolean;
  name: string;
  canEdit: boolean;
}) {
  const { run, pending, error } = useAction();
  const [src, setSrc] = useState<string | null>(null);
  const [version, setVersion] = useState(0);

  useEffect(() => {
    if (!hasPhoto) return;
    let active = true;
    void bff<DownloadInfo>("GET", `people/${personId}/photo`).then((result) => {
      if (active && result.ok) setSrc(browserDownloadUrl(result.data.url));
    });
    return () => {
      active = false;
    };
  }, [personId, hasPhoto, version]);

  async function upload(file: File) {
    const form = new FormData();
    form.set("file", file);
    const result = await run(() => uploadForm("PUT", `people/${personId}/photo`, form));
    if (result.ok) setVersion((v) => v + 1);
  }

  return (
    <div className="flex items-center gap-3">
      <div className="bg-surface-muted text-text-muted flex size-16 items-center justify-center overflow-hidden rounded-full">
        {src ? (
          // eslint-disable-next-line @next/next/no-img-element -- URL temporária (≤ 5 min) fora do otimizador
          <img src={src} alt={`Foto de ${name}`} className="size-full object-cover" />
        ) : (
          <UserRound className="size-8" aria-hidden="true" />
        )}
      </div>
      {canEdit ? (
        <label className="text-link inline-flex cursor-pointer items-center gap-1 text-sm font-medium">
          <Camera className="size-4" aria-hidden="true" />
          {pending ? "Enviando…" : hasPhoto ? "Trocar foto" : "Enviar foto"}
          <input
            type="file"
            accept={ACCEPTED_IMAGES}
            className="sr-only"
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) void upload(file);
              e.target.value = "";
            }}
          />
        </label>
      ) : null}
      {error ? (
        <span className="text-danger text-sm" role="alert">
          {error.detail}
        </span>
      ) : null}
    </div>
  );
}

/** Anonimização (RN-LGPD-004): elimina dados não exigidos pela guarda; não pode ser desfeita. */
export function AnonymizePerson({ personId, name }: { personId: string; name: string }) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const { run, pending, error } = useAction();

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const reason = String(new FormData(event.currentTarget).get("reason") ?? "");
    const result = await run(() => bff("POST", `people/${personId}/anonymize`, { reason }), {
      refresh: false,
    });
    if (result.ok) router.push("/app/pessoas");
  }

  const blocker =
    error?.code === "person_has_active_links" ? (error.fieldErrors["blockers"] ?? null) : null;

  return (
    <section className="border-danger/40 bg-surface flex max-w-2xl flex-col gap-3 rounded-md border p-4">
      <h3 className="text-sm font-semibold">Anonimizar pessoa</h3>
      <p className="text-text-muted text-sm">
        Se o titular pediu a eliminação, atenda em Privacidade, que guarda o protocolo e a resposta.
        Aqui, contatos, endereços, foto, saúde e laudos são eliminados. Nome, nascimento, CPF e
        documentos de identificação só ficam se houver registro a manter, como histórico escolar,
        contrato assinado ou pagamento. A pessoa sai das listas e da busca. Não é possível desfazer.
      </p>
      <div>
        <Button type="button" variant="danger" onClick={() => setOpen(true)}>
          <ShieldOff aria-hidden="true" />
          Anonimizar
        </Button>
      </div>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent role="alertdialog">
          <DialogTitle>Anonimizar {name}?</DialogTitle>
          <DialogDescription>
            A operação é definitiva e fica registrada na auditoria com o motivo.
          </DialogDescription>
          {error ? (
            <InlineAlert tone="danger" title="Anonimização bloqueada">
              {blocker
                ? blockerLabel(blocker)
                : (Object.values(error.fieldErrors)[0] ?? error.detail)}
            </InlineAlert>
          ) : null}
          <form onSubmit={onSubmit} className="flex flex-col gap-3" noValidate>
            <label className="flex flex-col gap-1 text-sm">
              <span className="font-medium">Motivo e protocolo do pedido</span>
              <Input
                name="reason"
                placeholder="Ex.: pedido do titular nº 2026/001"
                maxLength={500}
              />
            </label>
            <div className="flex justify-end gap-2">
              <Button type="button" variant="secondary" onClick={() => setOpen(false)}>
                Cancelar
              </Button>
              <Button type="submit" variant="danger" loading={pending}>
                Anonimizar definitivamente
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </section>
  );
}
