"use client";

import { AlertTriangle } from "lucide-react";

import { StatusPage } from "@/components/layout/status-page";
import { Button } from "@/components/ui/button";

/** Erro inesperado: mensagem genérica, sem detalhes internos; o digest ajuda o suporte. */
export default function ErrorPage({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <StatusPage
      icon={AlertTriangle}
      title="Algo deu errado"
      action={<Button onClick={reset}>Tentar novamente</Button>}
    >
      Não foi possível carregar esta página.
      {error.digest ? (
        <span className="mt-2 block text-xs">Código para o suporte: {error.digest}</span>
      ) : null}
    </StatusPage>
  );
}
