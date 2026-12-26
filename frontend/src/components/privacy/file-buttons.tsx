"use client";

import { Download } from "lucide-react";

import { Button } from "@/components/ui/button";
import { bff } from "@/lib/client/bff";
import { useAction } from "@/lib/client/use-action";
import { browserDownloadUrl } from "@/lib/people";

const FILES = [
  { extension: "pdf", label: "Baixar em PDF" },
  { extension: "json", label: "Baixar para outro sistema" },
] as const;

/** Arquivos com os dados do titular. O endereço é temporário e cada download fica na auditoria. */
export function FileButtons({ path, protocol }: { path: string; protocol: string }) {
  const { run, pending, error } = useAction();

  async function download(extension: string) {
    const result = await run<{ url: string }>(() => bff("POST", `${path}/files/${extension}`), {
      refresh: false,
    });
    if (result.ok) window.open(browserDownloadUrl(result.data.url), "_blank", "noopener");
  }

  return (
    <div className="flex flex-col gap-1">
      <div className="flex flex-wrap gap-2">
        {FILES.map((file) => (
          <Button
            key={file.extension}
            variant="secondary"
            disabled={pending}
            aria-label={`${file.label}, pedido ${protocol}`}
            onClick={() => void download(file.extension)}
          >
            <Download aria-hidden="true" />
            {file.label}
          </Button>
        ))}
      </div>
      {error ? (
        <p role="alert" className="text-danger text-sm">
          {error.detail}
        </p>
      ) : null}
    </div>
  );
}
