"use client";

import { Copy, Download } from "lucide-react";
import { useId, useState } from "react";

import { Button } from "@/components/ui/button";
import { InlineAlert } from "@/components/ui/inline-alert";

export interface RecoveryCodesProps {
  codes: readonly string[];
  onFinish: () => void;
  finishLabel?: string;
}

/**
 * Códigos de recuperação (T-005, etapa 2/2). Aparecem uma única vez: o usuário precisa
 * confirmar que os guardou antes de continuar.
 */
export function RecoveryCodes({ codes, onFinish, finishLabel = "Concluir" }: RecoveryCodesProps) {
  const checkboxId = useId();
  const [saved, setSaved] = useState(false);
  const [copied, setCopied] = useState(false);
  const text = `Códigos de recuperação ALVORVIA\nCada código pode ser usado uma única vez.\n\n${codes.join("\n")}\n`;

  function download() {
    const url = URL.createObjectURL(new Blob([text], { type: "text/plain;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "alvorvia-codigos-de-recuperacao.txt";
    link.click();
    URL.revokeObjectURL(url);
  }

  async function copy() {
    try {
      await navigator.clipboard.writeText(codes.join("\n"));
      setCopied(true);
    } catch {
      setCopied(false);
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <InlineAlert tone="warning" title="Guarde estes códigos em local seguro">
        Eles não serão mostrados novamente. Use um deles se perder o acesso ao aplicativo
        autenticador.
      </InlineAlert>
      <ul
        aria-label="Códigos de recuperação"
        className="bg-surface-muted grid grid-cols-2 gap-2 rounded-md p-4 font-mono text-sm"
      >
        {codes.map((code) => (
          <li key={code}>{code}</li>
        ))}
      </ul>
      <div className="flex flex-wrap gap-2">
        <Button variant="secondary" onClick={download}>
          <Download aria-hidden="true" />
          Baixar .txt
        </Button>
        <Button variant="secondary" onClick={() => void copy()}>
          <Copy aria-hidden="true" />
          {copied ? "Copiado" : "Copiar"}
        </Button>
      </div>
      <div className="flex items-center gap-2">
        <input
          id={checkboxId}
          type="checkbox"
          checked={saved}
          onChange={(event) => setSaved(event.target.checked)}
          className="size-4"
        />
        <label htmlFor={checkboxId} className="text-sm">
          Guardei meus códigos
        </label>
      </div>
      <Button size="lg" disabled={!saved} onClick={onFinish}>
        {finishLabel}
      </Button>
    </div>
  );
}
