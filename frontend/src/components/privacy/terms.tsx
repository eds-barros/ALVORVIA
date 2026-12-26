"use client";

import { Archive, FilePenLine, Plus } from "lucide-react";
import { useState } from "react";

import { FormDialog, TEXTAREA } from "@/components/curriculum/catalog";
import { Button } from "@/components/ui/button";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import type { ConsentTerm } from "@/lib/privacy";

/** Publica um termo novo ou, com `term`, a próxima versão dele. */
export function PublishTerm({ term }: { term?: ConsentTerm }) {
  const { run, pending, error, setError } = useAction();

  async function submit(data: FormData) {
    const result = await run(() =>
      bff("POST", "privacy/terms", {
        purpose: term?.purpose ?? data.get("purpose"),
        body: data.get("body"),
      }),
    );
    return result.ok;
  }

  return (
    <FormDialog
      trigger={(open) => (
        <Button variant={term ? "secondary" : "primary"} onClick={open}>
          {term ? <FilePenLine aria-hidden="true" /> : <Plus aria-hidden="true" />}
          {term ? "Publicar nova versão" : "Novo termo"}
        </Button>
      )}
      title={term ? `Nova versão: ${term.purpose}` : "Novo termo"}
      description={
        term
          ? "Os aceites da versão atual continuam registrados. As famílias são convidadas a aceitar o texto novo."
          : "O termo aparece no portal, e a família decide se aceita. Use um termo para cada finalidade."
      }
      submitLabel="Publicar"
      errorTitle="Não foi possível publicar"
      onSubmit={submit}
      error={error}
      pending={pending}
      reset={() => setError(null)}
    >
      {(err) => (
        <>
          {term ? null : (
            <Field
              id="term-purpose"
              label="Finalidade"
              hint="Ex.: Uso de imagem em redes sociais"
              className="sm:col-span-2"
              {...err("purpose")}
            >
              {(control) => <Input {...control} name="purpose" maxLength={80} autoComplete="off" />}
            </Field>
          )}
          <Field
            id="term-body"
            label="Texto do termo"
            hint="Peça a revisão do Encarregado e do Jurídico antes de publicar."
            className="sm:col-span-2"
            {...err("body")}
          >
            {(control) => (
              <textarea
                {...control}
                name="body"
                rows={8}
                maxLength={10000}
                defaultValue={term?.body ?? ""}
                className={TEXTAREA}
              />
            )}
          </Field>
        </>
      )}
    </FormDialog>
  );
}

/** Tira o termo do portal sem revogar os aceites já dados. */
export function RetireTerm({ term }: { term: ConsentTerm }) {
  const { run, pending, error, setError } = useAction();
  const [open, setOpen] = useState(false);

  async function confirm() {
    const result = await run(() => bff("POST", `privacy/terms/${term.id}/retire`));
    if (result.ok) setOpen(false);
  }

  return (
    <>
      <Button
        variant="ghost"
        onClick={() => {
          setError(null);
          setOpen(true);
        }}
      >
        <Archive aria-hidden="true" />
        Deixar de oferecer
      </Button>
      <ConfirmDialog
        open={open}
        onOpenChange={setOpen}
        title={`Deixar de oferecer: ${term.purpose}`}
        consequence="Novas pessoas não veem mais o termo. Quem já aceitou continua com o aceite valendo e pode revogar no portal."
        confirmLabel="Deixar de oferecer"
        loading={pending}
        onConfirm={() => void confirm()}
      >
        {error ? (
          <InlineAlert tone="danger" title="Não foi possível concluir">
            {error.detail}
          </InlineAlert>
        ) : null}
      </ConfirmDialog>
    </>
  );
}

/** Revogação pedida à escola, por exemplo por quem não usa o portal. */
export function RevokeConsent({ id, name }: { id: string; name: string }) {
  const { run, pending, error, setError } = useAction();
  const [open, setOpen] = useState(false);
  const [reason, setReason] = useState("");
  const fieldError = error?.fieldErrors["reason"];

  async function confirm() {
    const result = await run(() => bff("POST", `privacy/consents/${id}/revoke`, { reason }));
    if (result.ok) setOpen(false);
  }

  return (
    <>
      <Button
        variant="secondary"
        size="sm"
        aria-label={`Revogar o consentimento de ${name}`}
        onClick={() => {
          setError(null);
          setReason("");
          setOpen(true);
        }}
      >
        Revogar
      </Button>
      <ConfirmDialog
        open={open}
        onOpenChange={setOpen}
        title={`Revogar o consentimento de ${name}`}
        consequence="Os aceites desta finalidade deixam de valer a partir de agora. O registro continua guardado."
        confirmLabel="Revogar"
        destructive
        loading={pending}
        confirmDisabled={reason.trim() === ""}
        onConfirm={() => void confirm()}
      >
        {error && !fieldError ? (
          <InlineAlert tone="danger" title="Não foi possível revogar">
            {error.detail}
          </InlineAlert>
        ) : null}
        <Field
          id="revoke-reason"
          label="Quem pediu e como"
          {...(fieldError ? { error: fieldError } : {})}
        >
          {(control) => (
            <Input
              {...control}
              value={reason}
              maxLength={300}
              autoComplete="off"
              onChange={(e) => setReason(e.target.value)}
            />
          )}
        </Field>
      </ConfirmDialog>
    </>
  );
}
