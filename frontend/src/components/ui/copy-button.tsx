"use client";

import { Copy } from "lucide-react";
import { useState } from "react";

import { Button, type ButtonProps } from "@/components/ui/button";

/** Copia um texto e anuncia o resultado. */
export function CopyButton({
  value,
  success = "Copiado.",
  children,
  ...props
}: ButtonProps & { value: string; success?: string }) {
  const [message, setMessage] = useState("");

  async function copy() {
    try {
      await navigator.clipboard.writeText(value);
      setMessage(success);
    } catch {
      setMessage("Não foi possível copiar. Selecione o texto e copie.");
    }
  }

  return (
    <div className="flex flex-col gap-1">
      <Button {...props} onClick={() => void copy()}>
        <Copy aria-hidden="true" />
        {children}
      </Button>
      <span role="status" className="text-text-muted text-sm">
        {message}
      </span>
    </div>
  );
}
