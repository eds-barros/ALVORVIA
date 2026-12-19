"use client";

import { useRouter } from "next/navigation";
import { useCallback, useState } from "react";

import { redirectToLogin, type BffError, type BffResult } from "@/lib/client/bff";

/**
 * Executa uma mutação no BFF e, se der certo, recarrega os dados da página no servidor
 * (`router.refresh()`). Sessão encerrada (401) leva ao login.
 */
export function useAction() {
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<BffError | null>(null);

  const run = useCallback(
    async <T>(
      call: () => Promise<BffResult<T>>,
      options: { refresh?: boolean } = {},
    ): Promise<BffResult<T>> => {
      setPending(true);
      setError(null);
      const result = await call();
      setPending(false);
      if (result.ok) {
        if (options.refresh !== false) router.refresh();
      } else if (result.error.status === 401) {
        redirectToLogin();
      } else {
        setError(result.error);
      }
      return result;
    },
    [router],
  );

  return { run, pending, error, setError };
}
