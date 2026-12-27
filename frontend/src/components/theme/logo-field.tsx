"use client";

import { ImageUp } from "lucide-react";
import { useId, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { bff, NETWORK_ERROR, toBffResult, type BffResult } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";

import { SchoolLogo } from "./school-logo";

const LOGO = "institution/branding/logo";
const MAX_BYTES = 1024 * 1024;

async function sendLogo(file: File): Promise<BffResult<{ visible: boolean }>> {
  const body = new FormData();
  body.append("file", file);
  try {
    const init: RequestInit = { method: "PUT", credentials: "same-origin", body };
    return await toBffResult(await fetch(`/api/bff/${LOGO}`, init));
  } catch {
    return { ok: false, error: NETWORK_ERROR };
  }
}

/** Logotipo da escola (HU-PLT-004): grava ao escolher o arquivo; aparece no login e no cabeçalho. */
export function LogoField({ logoUrl }: { logoUrl: string | null }) {
  const id = useId();
  const input = useRef<HTMLInputElement>(null);
  const [message, setMessage] = useState<string | null>(null);
  const { run, pending, error, setError } = useAction();

  async function onFile(file: File | undefined) {
    if (input.current) input.current.value = "";
    if (!file) return;
    setMessage(null);
    setError(null);
    if (file.size > MAX_BYTES) {
      setMessage("O arquivo passa do limite de 1 MB.");
      return;
    }
    const result = await run(() => sendLogo(file));
    if (result.ok) {
      setMessage(
        result.data.visible
          ? "Logotipo salvo."
          : "Arquivo em verificação. O logotipo aparece em alguns instantes.",
      );
    }
  }

  async function onRemove() {
    setMessage(null);
    const result = await run(() => bff("DELETE", LOGO));
    if (result.ok) setMessage("Logotipo removido.");
  }

  return (
    <div className="flex flex-col gap-3">
      <div>
        <p className="font-bold">Logotipo</p>
        <p id={`${id}-dica`} className="text-text-muted text-sm">
          PNG, JPEG ou WEBP de até 1 MB. Aparece na tela de entrada e no cabeçalho.
        </p>
      </div>
      {logoUrl ? (
        <SchoolLogo src={logoUrl} className="border-border h-20 w-full border p-2" />
      ) : null}
      <div className="flex flex-wrap gap-2">
        <input
          ref={input}
          id={id}
          type="file"
          accept="image/png,image/jpeg,image/webp"
          aria-label="Enviar logotipo"
          aria-describedby={`${id}-dica`}
          tabIndex={-1}
          className="sr-only"
          onChange={(event) => void onFile(event.target.files?.[0])}
        />
        <Button variant="secondary" loading={pending} onClick={() => input.current?.click()}>
          {pending ? null : <ImageUp aria-hidden="true" />}
          {logoUrl ? "Trocar logotipo" : "Escolher arquivo"}
        </Button>
        {logoUrl ? (
          <Button variant="ghost" disabled={pending} onClick={() => void onRemove()}>
            Remover
          </Button>
        ) : null}
      </div>
      <p role="status" className={error ? "text-danger text-sm" : "text-sm empty:hidden"}>
        {error ? error.detail : message}
      </p>
    </div>
  );
}
