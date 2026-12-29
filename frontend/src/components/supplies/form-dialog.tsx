"use client";

import { useState, type FormEvent, type ReactNode } from "react";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { InlineAlert } from "@/components/ui/inline-alert";
import type { BffResult } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";

export type FieldErrors = (name: string) => { error?: string };

/** Janela com formulário do almoxarifado: abre, envia, mostra o erro e fecha quando dá certo. */
export function FormDialog({
  trigger,
  title,
  description,
  submitLabel = "Salvar",
  disabled = false,
  onOpen,
  onSubmit,
  children,
}: {
  trigger: (open: () => void) => ReactNode;
  title: string;
  description: string;
  submitLabel?: string;
  disabled?: boolean;
  onOpen?: () => void;
  onSubmit: (form: FormData) => Promise<BffResult<unknown>>;
  children: (errors: FieldErrors) => ReactNode;
}) {
  const { run, pending, error, setError } = useAction();
  const [open, setOpen] = useState(false);
  const errors: FieldErrors = (name) => {
    const message = error?.fieldErrors[name];
    return message ? { error: message } : {};
  };

  function toggle(value: boolean) {
    setOpen(value);
    setError(null);
    if (value) onOpen?.();
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const result = await run(() => onSubmit(form));
    if (result.ok) setOpen(false);
  }

  return (
    <Dialog open={open} onOpenChange={toggle}>
      {trigger(() => toggle(true))}
      <DialogContent className="max-h-[calc(100dvh-2rem)] overflow-y-auto">
        <DialogTitle>{title}</DialogTitle>
        <DialogDescription>{description}</DialogDescription>
        <form onSubmit={submit} noValidate className="flex flex-col gap-4">
          {error ? (
            <InlineAlert tone="danger" title="Não foi possível salvar">
              {error.detail}
            </InlineAlert>
          ) : null}
          {children(errors)}
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => toggle(false)}>
              Voltar
            </Button>
            <Button type="submit" loading={pending} disabled={disabled}>
              {submitLabel}
            </Button>
          </div>
        </form>
      </DialogContent>
    </Dialog>
  );
}

/** Texto de um campo do formulário, sem espaços nas pontas. */
export const text = (form: FormData, name: string): string => String(form.get(name) ?? "").trim();
