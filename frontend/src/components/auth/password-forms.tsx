"use client";

import { CheckCircle2 } from "lucide-react";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { InlineAlert } from "@/components/ui/inline-alert";
import { Input } from "@/components/ui/input";
import { PasswordInput } from "@/components/ui/password-input";
import { authMessage } from "@/lib/auth/messages";
import { authAction, type BffError } from "@/lib/client/bff";

export const PASSWORD_HINT =
  "Use ao menos 10 caracteres. Evite dados pessoais e senhas usadas em outros sites.";

function Done({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div role="status" className="flex flex-col items-start gap-3">
      <CheckCircle2 className="text-success size-8" aria-hidden="true" />
      <p className="font-semibold">{title}</p>
      <div className="text-text-muted text-sm">{children}</div>
    </div>
  );
}

interface NewPasswordErrors {
  form?: string;
  password?: string;
  confirm?: string;
}

/** Valida senha e confirmação no cliente; a política completa é aplicada pela API. */
function checkNewPassword(password: string, confirm: string): NewPasswordErrors {
  if (password.length < 10) return { password: "A senha precisa ter ao menos 10 caracteres." };
  if (password !== confirm) return { confirm: "As senhas não conferem." };
  return {};
}

function apiPasswordErrors(error: BffError, field: string): NewPasswordErrors {
  const fieldError = error.fieldErrors[field];
  if (fieldError) return { password: fieldError };
  return { form: authMessage(error.code, error.detail) };
}

/** T-004: pedido de redefinição. A resposta é sempre a mesma, exista a conta ou não. */
export function ForgotPasswordForm() {
  const [sent, setSent] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const login = String(new FormData(event.currentTarget).get("login") ?? "").trim();
    if (!login) {
      setError("Informe o e-mail ou CPF.");
      return;
    }
    setError(null);
    setSubmitting(true);
    const result = await authAction("password-forgot", { login });
    setSubmitting(false);
    if (result.ok) setSent(true);
    else setError(authMessage(result.error.code, result.error.detail));
  }

  if (sent) {
    return (
      <Done title="Verifique seu e-mail">
        Se houver uma conta com esses dados, enviamos um link para redefinir a senha. O link vale
        por 1 hora.{" "}
        <a href="/login" className="text-link font-medium underline">
          Voltar ao login
        </a>
      </Done>
    );
  }

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
      {error ? (
        <InlineAlert tone="danger" title="Não foi possível enviar">
          {error}
        </InlineAlert>
      ) : null}
      <Field id="login" label="E-mail ou CPF">
        {(control) => <Input {...control} name="login" autoComplete="username" />}
      </Field>
      <Button type="submit" size="lg" loading={submitting}>
        Enviar link
      </Button>
      <a href="/login" className="text-link text-sm font-medium underline">
        Voltar ao login
      </a>
    </form>
  );
}

function NewPasswordFields({ errors }: { errors: NewPasswordErrors }) {
  return (
    <>
      <Field
        id="new-password"
        label="Nova senha"
        hint={PASSWORD_HINT}
        {...(errors.password ? { error: errors.password } : {})}
      >
        {(control) => <PasswordInput {...control} name="password" autoComplete="new-password" />}
      </Field>
      <Field
        id="confirm-password"
        label="Confirme a nova senha"
        {...(errors.confirm ? { error: errors.confirm } : {})}
      >
        {(control) => <PasswordInput {...control} name="confirm" autoComplete="new-password" />}
      </Field>
    </>
  );
}

/** Redefinição pelo link do e-mail (`/redefinir-senha?uid=&token=`). */
export function ResetPasswordForm({ uid, token }: { uid: string; token: string }) {
  const [done, setDone] = useState(false);
  const [errors, setErrors] = useState<NewPasswordErrors>({});
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const password = String(data.get("password") ?? "");
    const local = checkNewPassword(password, String(data.get("confirm") ?? ""));
    setErrors(local);
    if (Object.keys(local).length > 0) return;
    setSubmitting(true);
    const result = await authAction("password-reset", { uid, token, new_password: password });
    setSubmitting(false);
    if (result.ok) setDone(true);
    else setErrors(apiPasswordErrors(result.error, "new_password"));
  }

  if (done) {
    return (
      <Done title="Senha alterada">
        Por segurança, encerramos as sessões abertas.{" "}
        <a href="/login" className="text-link font-medium underline">
          Entrar com a nova senha
        </a>
      </Done>
    );
  }

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
      {errors.form ? (
        <InlineAlert
          tone="danger"
          title="Não foi possível alterar a senha"
          action={
            <a href="/esqueci-senha" className="text-link text-sm font-medium underline">
              Pedir um novo link
            </a>
          }
        >
          {errors.form}
        </InlineAlert>
      ) : null}
      <NewPasswordFields errors={errors} />
      <Button type="submit" size="lg" loading={submitting}>
        Salvar nova senha
      </Button>
    </form>
  );
}

/** Aceite do convite (`/convite?token=`): define a senha (conta nova) ou confirma a atual. */
export function InvitationForm({ token }: { token: string }) {
  const [done, setDone] = useState(false);
  const [errors, setErrors] = useState<NewPasswordErrors>({});
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const password = String(data.get("password") ?? "");
    const local = checkNewPassword(password, String(data.get("confirm") ?? ""));
    setErrors(local);
    if (Object.keys(local).length > 0) return;
    setSubmitting(true);
    const displayName = String(data.get("display_name") ?? "").trim();
    const result = await authAction("invitation-accept", {
      token,
      password,
      ...(displayName ? { display_name: displayName } : {}),
    });
    setSubmitting(false);
    if (result.ok) setDone(true);
    else setErrors(apiPasswordErrors(result.error, "password"));
  }

  if (done) {
    return (
      <Done title="Convite aceito">
        Seu acesso está ativo.{" "}
        <a href="/login" className="text-link font-medium underline">
          Entrar
        </a>
      </Done>
    );
  }

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
      {errors.form ? (
        <InlineAlert tone="danger" title="Não foi possível aceitar o convite">
          {errors.form}
        </InlineAlert>
      ) : null}
      <p className="text-text-muted text-sm">
        Se você já tem uma conta no ALVORVIA, use a sua senha atual nos dois campos.
      </p>
      <Field id="display-name" label="Como prefere ser chamado" optional>
        {(control) => <Input {...control} name="display_name" autoComplete="name" />}
      </Field>
      <NewPasswordFields errors={errors} />
      <Button type="submit" size="lg" loading={submitting}>
        Aceitar convite
      </Button>
    </form>
  );
}
