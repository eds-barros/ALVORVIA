"use client";

import { Building2, ChevronRight, LayoutDashboard } from "lucide-react";
import { useCallback, useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { PasswordInput } from "@/components/ui/password-input";
import type { AuthClientResult, ContextOption } from "@/lib/auth/actions";
import { authMessage, restartsLogin } from "@/lib/auth/messages";
import { authAction, type BffError } from "@/lib/client/bff";

import { MfaSetup, type MfaSetupData } from "./mfa-setup";
import { RecoveryCodes } from "./recovery-codes";

export type LoginStep =
  | { name: "credentials" }
  | { name: "mfa" }
  | { name: "mfa_setup" }
  | { name: "recovery"; codes: string[] }
  | { name: "select"; options: ContextOption[] };

export interface LoginFlowProps {
  /** Destino após o login, já validado no servidor (`safeNextPath`). */
  nextPath: string;
  /** Etapa inicial (stories e testes). */
  initialStep?: LoginStep;
  /** Dados do QR Code já carregados (stories e testes). */
  initialSetup?: MfaSetupData;
  /** Navegação após o login; por padrão, navegação completa (descarta o cache do roteador). */
  onAuthenticated?: (path: string) => void;
}

const TITLES: Record<LoginStep["name"], string> = {
  credentials: "Entrar",
  mfa: "Verificação em duas etapas",
  mfa_setup: "Proteja sua conta",
  recovery: "Códigos de recuperação",
  select: "Onde você quer entrar?",
};

function defaultNavigate(path: string) {
  window.location.assign(path);
}

/**
 * Fluxo de login (T-001, T-002, T-003 e T-005): credenciais → MFA (ou configuração do MFA,
 * quando o perfil exige) → escolha do contexto (somente no Console). Os tokens ficam em
 * cookies httpOnly gravados pelo BFF; o componente só conhece a próxima etapa.
 */
export function LoginFlow({
  nextPath,
  initialStep = { name: "credentials" },
  initialSetup,
  onAuthenticated = defaultNavigate,
}: LoginFlowProps) {
  const [step, setStep] = useState<LoginStep>(initialStep);
  const [notice, setNotice] = useState<string | null>(null);

  const advance = useCallback(
    (result: AuthClientResult) => {
      setNotice(null);
      switch (result.status) {
        case "authenticated":
          if (result.recovery_codes && result.recovery_codes.length > 0) {
            setStep({ name: "recovery", codes: result.recovery_codes });
          } else {
            onAuthenticated(nextPath);
          }
          return;
        case "mfa_required":
          setStep({ name: "mfa" });
          return;
        case "mfa_setup_required":
          setStep({ name: "mfa_setup" });
          return;
        case "select_tenant":
          setStep({ name: "select", options: result.options ?? [] });
          return;
        default:
          onAuthenticated(nextPath);
      }
    },
    [nextPath, onAuthenticated],
  );

  const restart = useCallback((error: BffError) => {
    setNotice(authMessage(error.code, error.detail));
    setStep({ name: "credentials" });
  }, []);

  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-2xl font-semibold">{TITLES[step.name]}</h1>
      {notice ? (
        <InlineAlert tone="warning" title="Entre novamente">
          {notice}
        </InlineAlert>
      ) : null}
      {step.name === "credentials" ? <CredentialsStep onResult={advance} /> : null}
      {step.name === "mfa" ? <MfaStep onResult={advance} onRestart={restart} /> : null}
      {step.name === "mfa_setup" ? (
        <MfaSetup
          required
          onConfirmed={(result) => advance(result as AuthClientResult)}
          onFatalError={restart}
          {...(initialSetup ? { initialData: initialSetup } : {})}
        />
      ) : null}
      {step.name === "recovery" ? (
        <RecoveryCodes codes={step.codes} onFinish={() => onAuthenticated(nextPath)} />
      ) : null}
      {step.name === "select" ? (
        <ContextPicker options={step.options} onResult={advance} onRestart={restart} />
      ) : null}
    </div>
  );
}

function CredentialsStep({ onResult }: { onResult: (result: AuthClientResult) => void }) {
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const login = String(data.get("login") ?? "").trim();
    const password = String(data.get("password") ?? "");
    if (!login || !password) {
      setError("Informe o e-mail ou CPF e a senha.");
      return;
    }
    setError(null);
    setSubmitting(true);
    const result = await authAction<AuthClientResult>("login", { login, password });
    setSubmitting(false);
    if (result.ok) onResult(result.data);
    else setError(authMessage(result.error.code, result.error.detail));
  }

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
      {error ? (
        <InlineAlert tone="danger" title="Não foi possível entrar">
          {error}
        </InlineAlert>
      ) : null}
      <Field id="login" label="E-mail ou CPF">
        {(control) => <Input {...control} name="login" autoComplete="username" className="h-12" />}
      </Field>
      <Field id="password" label="Senha">
        {(control) => (
          <PasswordInput
            {...control}
            name="password"
            autoComplete="current-password"
            className="h-12"
          />
        )}
      </Field>
      <Button type="submit" size="lg" className="mt-1 h-12" loading={submitting}>
        Entrar
      </Button>
      <a
        href="/esqueci-senha"
        className="text-link self-center py-1 text-sm font-medium underline-offset-4 hover:underline"
      >
        Esqueci minha senha
      </a>
    </form>
  );
}

function MfaStep({
  onResult,
  onRestart,
}: {
  onResult: (result: AuthClientResult) => void;
  onRestart: (error: BffError) => void;
}) {
  const [useRecovery, setUseRecovery] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const code = String(new FormData(event.currentTarget).get("code") ?? "").trim();
    if (!useRecovery && !/^\d{6}$/.test(code.replace(/\s/g, ""))) {
      setError("Digite os 6 dígitos mostrados no aplicativo.");
      return;
    }
    if (useRecovery && code.length < 6) {
      setError("Digite um dos seus códigos de recuperação.");
      return;
    }
    setError(null);
    setSubmitting(true);
    const result = await authAction<AuthClientResult>("mfa-verify", {
      code: useRecovery ? code : code.replace(/\s/g, ""),
    });
    setSubmitting(false);
    if (result.ok) onResult(result.data);
    else if (restartsLogin(result.error.code)) onRestart(result.error);
    else setError(authMessage(result.error.code, result.error.detail));
  }

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
      <p className="text-text-muted text-sm">
        {useRecovery
          ? "Digite um dos códigos de recuperação que você guardou. Cada código vale uma vez."
          : "Digite o código de 6 dígitos do seu aplicativo autenticador."}
      </p>
      {useRecovery ? (
        <Field
          key="recovery"
          id="mfa-code"
          label="Código de recuperação"
          {...(error ? { error } : {})}
        >
          {(control) => <Input {...control} name="code" autoComplete="off" />}
        </Field>
      ) : (
        <Field key="totp" id="mfa-code" label="Código de 6 dígitos" {...(error ? { error } : {})}>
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
      )}
      <Button type="submit" size="lg" className="mt-1 h-12" loading={submitting}>
        Verificar
      </Button>
      <button
        type="button"
        className="text-link self-start text-sm font-medium underline"
        onClick={() => {
          setUseRecovery((value) => !value);
          setError(null);
        }}
      >
        {useRecovery ? "Usar o código do aplicativo" : "Usar um código de recuperação"}
      </button>
    </form>
  );
}

function ContextPicker({
  options,
  onResult,
  onRestart,
}: {
  options: readonly ContextOption[];
  onResult: (result: AuthClientResult) => void;
  onRestart: (error: BffError) => void;
}) {
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function enterPlatform() {
    setBusy(true);
    const result = await authAction<AuthClientResult>("select", { target: "platform" });
    setBusy(false);
    if (result.ok) onResult(result.data);
    else if (restartsLogin(result.error.code)) onRestart(result.error);
    else setError(authMessage(result.error.code, result.error.detail));
  }

  if (options.length === 0) {
    return (
      <InlineAlert tone="warning" title="Nenhum acesso disponível">
        Sua conta não possui acesso ativo a nenhuma instituição.
      </InlineAlert>
    );
  }

  return (
    <div className="flex flex-col gap-3">
      {error ? (
        <InlineAlert tone="danger" title="Não foi possível entrar">
          {error}
        </InlineAlert>
      ) : null}
      <ul className="flex flex-col gap-2">
        {options.map((option) => (
          <li key={option.target}>
            {option.type === "platform" ? (
              <button
                type="button"
                disabled={busy}
                onClick={() => void enterPlatform()}
                className="border-border hover:bg-surface-muted flex w-full items-center gap-3 rounded-md border p-4 text-left"
              >
                <LayoutDashboard className="size-5" aria-hidden="true" />
                <span className="flex-1 font-medium">Console da Plataforma</span>
                <ChevronRight className="size-4" aria-hidden="true" />
              </button>
            ) : (
              <a
                href={option.url ?? "#"}
                className="border-border hover:bg-surface-muted flex w-full items-center gap-3 rounded-md border p-4"
              >
                <Building2 className="size-5" aria-hidden="true" />
                <span className="flex flex-1 flex-col">
                  <span className="font-medium">{option.tenant?.display_name}</span>
                  <span className="text-text-muted text-sm">
                    Entrar pelo endereço da instituição
                  </span>
                </span>
                <ChevronRight className="size-4" aria-hidden="true" />
              </a>
            )}
          </li>
        ))}
      </ul>
    </div>
  );
}
