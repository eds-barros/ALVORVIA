"use client";

import { useEffect, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { authMessage } from "@/lib/auth/messages";
import { authAction, type BffError } from "@/lib/client/bff";

export interface MfaSetupData {
  secret: string;
  /** QR Code como `data:image/svg+xml;base64,...` (gerado pela API). */
  qr: string;
}

export interface MfaSetupProps {
  /** Texto de abertura: obrigatório pelo perfil ou recomendado. */
  required: boolean;
  /** Recebe o corpo da confirmação (`authenticated` no login, `mfa_enabled` na conta). */
  onConfirmed: (result: { status: string; recovery_codes?: string[] }) => void;
  /** Erro que reinicia o fluxo (pré-autenticação expirada). */
  onFatalError?: (error: BffError) => void;
  /** Para stories e testes: dados já carregados. */
  initialData?: MfaSetupData;
}

/** Ativação do TOTP (T-005, etapa 1/2). */
export function MfaSetup({ required, onConfirmed, onFatalError, initialData }: MfaSetupProps) {
  const [data, setData] = useState<MfaSetupData | null>(initialData ?? null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [showKey, setShowKey] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (initialData) return;
    let active = true;
    void authAction<MfaSetupData>("mfa-setup").then((result) => {
      if (!active) return;
      if (result.ok) setData(result.data);
      else if (onFatalError && result.error.status === 401) onFatalError(result.error);
      else setLoadError(authMessage(result.error.code, result.error.detail));
    });
    return () => {
      active = false;
    };
  }, [initialData, onFatalError]);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const code = String(new FormData(event.currentTarget).get("code") ?? "").replace(/\s/g, "");
    if (!/^\d{6}$/.test(code)) {
      setError("Digite os 6 dígitos mostrados no aplicativo.");
      return;
    }
    setError(null);
    setSubmitting(true);
    const result = await authAction<{ status: string; recovery_codes?: string[] }>("mfa-confirm", {
      code,
    });
    setSubmitting(false);
    if (result.ok) {
      onConfirmed(result.data);
      return;
    }
    if (onFatalError && result.error.status === 401 && result.error.code !== "mfa_invalid_code") {
      onFatalError(result.error);
      return;
    }
    setError(authMessage(result.error.code, result.error.detail));
  }

  return (
    <div className="flex flex-col gap-4">
      <p className="text-text-muted text-sm">
        {required
          ? "Seu perfil exige verificação em duas etapas."
          : "Recomendado: proteja sua conta com a verificação em duas etapas."}
      </p>
      <ol className="flex list-decimal flex-col gap-3 pl-5 text-sm">
        <li>Instale um aplicativo autenticador (por exemplo, Google Authenticator ou Authy).</li>
        <li>
          Leia o QR Code com o aplicativo.
          <div className="mt-2">
            {data ? (
              // eslint-disable-next-line @next/next/no-img-element -- data URI gerado pela API
              <img
                src={data.qr}
                alt="QR Code para configurar o aplicativo autenticador"
                width={176}
                height={176}
                className="border-border rounded-md border bg-white p-2"
              />
            ) : loadError ? null : (
              <Skeleton className="size-44" />
            )}
          </div>
          {data ? (
            <div className="mt-2">
              <button
                type="button"
                className="text-link text-sm font-medium underline"
                aria-expanded={showKey}
                onClick={() => setShowKey((value) => !value)}
              >
                {showKey ? "Ocultar chave" : "Não consegue ler? Mostrar chave"}
              </button>
              {showKey ? <p className="mt-1 font-mono text-sm break-all">{data.secret}</p> : null}
            </div>
          ) : null}
        </li>
        <li>Digite o código gerado pelo aplicativo.</li>
      </ol>
      {loadError ? (
        <InlineAlert tone="danger" title="Não foi possível iniciar a configuração">
          {loadError}
        </InlineAlert>
      ) : null}
      <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
        <Field id="mfa-setup-code" label="Código de 6 dígitos" {...(error ? { error } : {})}>
          {(control) => (
            <Input
              {...control}
              name="code"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              pattern="[0-9]*"
            />
          )}
        </Field>
        <Button type="submit" size="lg" loading={submitting} disabled={!data}>
          Continuar
        </Button>
      </form>
    </div>
  );
}
