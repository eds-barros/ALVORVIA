"use client";

import { Download } from "lucide-react";
import type { ComponentProps } from "react";

import { Button } from "@/components/ui/button";
import { bffDownload } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";

/** Baixa um PDF gerado na hora e mostra o erro ao lado do botão. */
export function DownloadButton({
  path,
  filename,
  children,
  ...props
}: {
  /** Caminho no BFF, sem `/api/v1/`. */
  path: string;
  filename: string;
} & Pick<ComponentProps<typeof Button>, "children" | "variant" | "size" | "aria-label">) {
  const { run, pending, error } = useAction();
  return (
    <span className="inline-flex flex-col items-start gap-1">
      <Button
        variant="secondary"
        {...props}
        loading={pending}
        onClick={() => void run(() => bffDownload(path, filename), { refresh: false })}
      >
        <Download aria-hidden="true" />
        {children}
      </Button>
      {error ? (
        <span role="alert" className="text-danger text-sm">
          {error.detail}
        </span>
      ) : null}
    </span>
  );
}
