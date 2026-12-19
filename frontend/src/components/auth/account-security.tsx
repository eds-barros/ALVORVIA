"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ConfirmDialog } from "@/components/ui/dialog";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { PasswordInput } from "@/components/ui/password-input";
import { authMessage } from "@/lib/auth/messages";
import { authAction, bff, redirectToLogin } from "@/lib/client/bff";

import { MfaSetup } from "./mfa-setup";
import { PASSWORD_HINT } from "./password-forms";
import { RecoveryCodes } from "./recovery-codes";

function toLogin() {
  // eslint-disable-next-line @next/next/no-location-assign-relative-destination
  window.location.assign("/login");
}

/** Troca de senha (RF-IAM-003). Encerra todas as sessões, inclusive a atual (RN-IAM-004). */
export function ChangePasswordCard() {
  const [errors, setErrors] = useState<{ form?: string; current?: string; next?: string }>({});
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const current = String(data.get("current_password") ?? "");
    const next = String(data.get("new_password") ?? "");
    if (next.length < 10) {
      setErrors({ next: "A senha precisa ter ao menos 10 caracteres." });
      return;
    }
    if (next !== String(data.get("confirm") ?? "")) {
      setErrors({ next: "As senhas não conferem." });
      return;
    }
    setErrors({});
    setSubmitting(true);
    const result = await bff("POST", "auth/password/change", {
      current_password: current,
      new_password: next,
    });
    setSubmitting(false);
    if (result.ok) {
      await authAction("logout");
      toLogin();
      return;
    }
    if (result.error.status === 401) {
      redirectToLogin();
      return;
    }
    const fields = result.error.fieldErrors;
    if (result.error.code === "invalid_current_password") {
      setErrors({ current: "Senha atual incorreta." });
    } else if (fields.new_password) {
      setErrors({ next: fields.new_password });
    } else {
      setErrors({ form: authMessage(result.error.code, result.error.detail) });
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Senha</CardTitle>
      </CardHeader>
      <CardContent>
        <form onSubmit={onSubmit} noValidate className="flex max-w-md flex-col gap-4">
          {errors.form ? (
            <InlineAlert tone="danger" title="Não foi possível alterar a senha">
              {errors.form}
            </InlineAlert>
          ) : null}
          <Field
            id="current-password"
            label="Senha atual"
            {...(errors.current ? { error: errors.current } : {})}
          >
            {(control) => (
              <PasswordInput {...control} name="current_password" autoComplete="current-password" />
            )}
          </Field>
          <Field
            id="account-new-password"
            label="Nova senha"
            hint={PASSWORD_HINT}
            {...(errors.next ? { error: errors.next } : {})}
          >
            {(control) => (
              <PasswordInput {...control} name="new_password" autoComplete="new-password" />
            )}
          </Field>
          <Field id="account-confirm" label="Confirme a nova senha">
            {(control) => <PasswordInput {...control} name="confirm" autoComplete="new-password" />}
          </Field>
          <p className="text-text-muted text-sm">
            Ao trocar a senha, todas as sessões são encerradas e você entra de novo.
          </p>
          <Button type="submit" loading={submitting} className="self-start">
            Alterar senha
          </Button>
        </form>
      </CardContent>
    </Card>
  );
}

/** Verificação em duas etapas: ativação opcional quando o perfil não a exige. */
export function MfaCard({ enabled }: { enabled: boolean }) {
  const router = useRouter();
  const [stage, setStage] = useState<"idle" | "setup" | "codes">("idle");
  const [codes, setCodes] = useState<string[]>([]);

  return (
    <Card>
      <CardHeader>
        <CardTitle>Verificação em duas etapas</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        {stage === "idle" ? (
          enabled ? (
            <InlineAlert tone="success" title="Ativa">
              Ao entrar, pedimos o código do aplicativo autenticador. Para trocar de aparelho ou
              desativar, fale com o administrador da instituição.
            </InlineAlert>
          ) : (
            <>
              <p className="text-sm">
                Proteja sua conta pedindo um código do celular além da senha.
              </p>
              <Button className="self-start" onClick={() => setStage("setup")}>
                Ativar verificação em duas etapas
              </Button>
            </>
          )
        ) : null}
        {stage === "setup" ? (
          <div className="max-w-md">
            <MfaSetup
              required={false}
              onConfirmed={(result) => {
                setCodes(result.recovery_codes ?? []);
                setStage("codes");
              }}
              onFatalError={() => redirectToLogin()}
            />
          </div>
        ) : null}
        {stage === "codes" ? (
          <div className="max-w-md">
            <RecoveryCodes
              codes={codes}
              onFinish={() => {
                setStage("idle");
                router.refresh();
              }}
            />
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}

/** Encerra todas as sessões em todos os aparelhos (RF-IAM-010). */
export function SessionsCard() {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function logoutAll() {
    setBusy(true);
    const result = await authAction("logout-all");
    setBusy(false);
    if (result.ok) toLogin();
    else setError(result.error.detail);
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Sessões</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        {error ? (
          <InlineAlert tone="danger" title="Não foi possível encerrar as sessões">
            {error}
          </InlineAlert>
        ) : null}
        <p className="text-sm">
          Esqueceu a conta aberta em outro computador? Encerre todas as sessões, inclusive esta.
        </p>
        <Button variant="secondary" className="self-start" onClick={() => setOpen(true)}>
          Sair de todos os aparelhos
        </Button>
        <ConfirmDialog
          open={open}
          onOpenChange={setOpen}
          title="Sair de todos os aparelhos?"
          consequence="Todas as sessões são encerradas na hora, inclusive esta. Você precisará entrar de novo."
          confirmLabel="Sair de todos"
          destructive
          loading={busy}
          onConfirm={() => void logoutAll()}
        />
      </CardContent>
    </Card>
  );
}
