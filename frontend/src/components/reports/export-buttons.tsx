"use client";

import { FileSpreadsheet, FileText } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { bffDownload } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { cn } from "@/lib/utils";

const FORMATS = [
  { value: "xlsx", label: "Excel", icon: FileSpreadsheet },
  { value: "pdf", label: "PDF", icon: FileText },
] as const;

/** Exporta um relatório em Excel ou PDF. O arquivo é gerado na hora e a exportação fica na auditoria. */
export function ExportButtons({
  path,
  report,
  disabled = false,
  withVerb = false,
  className,
}: {
  /** Caminho no BFF com os filtros, sem `/api/v1/` nem o formato. */
  path: string;
  /** Nome do relatório, no rótulo do botão e no arquivo. */
  report: string;
  disabled?: boolean;
  /** Escreve "Exportar em Excel" no botão, quando nada ao lado explica o que ele faz. */
  withVerb?: boolean;
  className?: string;
}) {
  const { run, pending, error } = useAction();
  const [format, setFormat] = useState<string | null>(null);

  function download(value: string) {
    setFormat(value);
    const url = `${path}${path.includes("?") ? "&" : "?"}file_format=${value}`;
    void run(() => bffDownload(url, `${report}.${value}`), { refresh: false });
  }

  return (
    <div className={cn("flex flex-col gap-1", className)}>
      <div role="group" aria-label={`Exportar ${report}`} className="flex flex-wrap gap-2">
        {FORMATS.map(({ value, label, icon: Icon }) => (
          <Button
            key={value}
            type="button"
            variant="secondary"
            disabled={disabled || pending}
            loading={pending && format === value}
            aria-label={
              withVerb ? `Exportar em ${label}: ${report}` : `${label}: exportar ${report}`
            }
            onClick={() => download(value)}
          >
            <Icon aria-hidden="true" />
            {withVerb ? `Exportar em ${label}` : label}
          </Button>
        ))}
      </div>
      {error ? (
        <div role="alert" className="text-danger w-full text-sm">
          <p className="max-w-prose">{error.detail}</p>
        </div>
      ) : null}
    </div>
  );
}
