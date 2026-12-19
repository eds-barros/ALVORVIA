/**
 * Mensagens das telas de autenticação (wireframes T-001 a T-005).
 *
 * As mensagens da API já vêm em português; aqui ficam as que o wireframe fixa e as que
 * não podem revelar se a conta existe (RN-IAM-002).
 */
export const AUTH_MESSAGES: Readonly<Record<string, string>> = {
  invalid_credentials: "E-mail ou senha incorretos.",
  login_locked:
    "Acesso bloqueado temporariamente. Tente novamente em 15 minutos ou redefina sua senha.",
  mfa_invalid_code: "Código inválido. Confira o código no aplicativo e tente novamente.",
  preauth_expired: "Sua verificação expirou. Entre novamente.",
  preauth_invalid: "Sua verificação expirou. Entre novamente.",
  rate_limited: "Muitas tentativas. Aguarde um pouco e tente novamente.",
  use_tenant_host: "Entre pelo endereço da sua instituição.",
  token_expired: "Este link expirou. Solicite um novo.",
  invitation_expired: "Este convite expirou. Peça ao administrador um novo convite.",
  invitation_invalid: "Este convite não é válido ou já foi usado.",
};

export function authMessage(code: string, fallback: string): string {
  return AUTH_MESSAGES[code] ?? fallback;
}

/** Etapas que reiniciam o fluxo de login (pré-autenticação perdida). */
export function restartsLogin(code: string): boolean {
  return code === "preauth_expired" || code === "preauth_invalid";
}
