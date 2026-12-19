/**
 * Rotas de autenticação do BFF: `/api/auth/<ação>` (DT-07, ADR-0011 e ADR-0023).
 *
 * O navegador nunca recebe tokens. O BFF chama `/api/v1/auth/*`, guarda access, refresh e
 * pré-autenticação em cookies httpOnly e devolve só o que a tela precisa: a próxima etapa,
 * o resumo da sessão e, uma única vez, os códigos de recuperação.
 */
import { z } from "zod";

import { isProblem, problemBody, problemResponse } from "@/lib/api/problem";
import { callApi, type ApiCallContext, type ApiResult } from "@/lib/auth/api";
import { ensureFreshSession, withLeadingCookies } from "@/lib/auth/fresh-session";
import { parseIssuedTokens } from "@/lib/auth/refresh";
import { guardBffRequest } from "@/lib/bff/handler";
import { clientIpFrom } from "@/lib/client-ip";
import type { ServerConfig } from "@/lib/config";
import {
  clearSessionCookies,
  preauthSetCookie,
  readCookie,
  serializeCookie,
  expiredCookieOptions,
  sessionCookieNames,
  sessionSetCookies,
} from "@/lib/session";

export const AUTH_ACTIONS = [
  "login",
  "mfa-verify",
  "select",
  "mfa-setup",
  "mfa-confirm",
  "password-forgot",
  "password-reset",
  "invitation-accept",
  "logout",
  "logout-all",
] as const;
export type AuthAction = (typeof AUTH_ACTIONS)[number];

export function isAuthAction(value: string): value is AuthAction {
  return (AUTH_ACTIONS as readonly string[]).includes(value);
}

const SESSION_ACTIONS: ReadonlySet<AuthAction> = new Set([
  "mfa-setup",
  "mfa-confirm",
  "logout",
  "logout-all",
]);
const PREAUTH_ACTIONS: ReadonlySet<AuthAction> = new Set(["mfa-setup", "mfa-confirm"]);

/** Limite do corpo JSON das rotas de autenticação. */
export const MAX_AUTH_BODY_BYTES = 16 * 1024;

const loginSchema = z.object({
  login: z.string().trim().min(1).max(254),
  password: z.string().min(1).max(256),
});
const codeSchema = z.object({ code: z.string().trim().min(6).max(20) });
const totpSchema = z.object({ code: z.string().regex(/^[0-9]{6}$/) });
const selectSchema = z.object({
  target: z.string().regex(/^(platform|tenant:[0-9a-f-]{36})$/),
});
const forgotSchema = z.object({ login: z.string().trim().min(1).max(254) });
const resetSchema = z.object({
  uid: z.string().min(1).max(100),
  token: z.string().min(1).max(200),
  new_password: z.string().min(1).max(256),
});
const invitationSchema = z.object({
  token: z.string().min(1).max(2000),
  password: z.string().min(1).max(256),
  display_name: z.string().trim().max(120).optional(),
});

export interface ContextOption {
  target: string;
  type: "tenant" | "platform";
  tenant: { id: string; slug: string; display_name: string } | null;
  /** Para instituições: endereço de login no host do tenant (os cookies são por host). */
  url: string | null;
}

export interface AuthClientResult {
  status:
    | "authenticated"
    | "mfa_required"
    | "select_tenant"
    | "mfa_setup_required"
    | "mfa_enabled"
    | "accepted"
    | "done";
  session?: unknown;
  options?: ContextOption[];
  recovery_codes?: string[];
}

interface ActionEnv {
  config: ServerConfig;
  api: ApiCallContext;
  hostKind: "tenant" | "console";
  preauth: string | null;
  access: string | null;
  refresh: string | null;
}

function json(body: unknown, status: number, requestId: string, cookies: string[] = []): Response {
  const headers = new Headers({
    "Content-Type": "application/json",
    "Cache-Control": "no-store",
    "X-Request-ID": requestId,
  });
  for (const cookie of cookies) headers.append("Set-Cookie", cookie);
  return new Response(JSON.stringify(body), { status, headers });
}

function noContent(requestId: string, cookies: string[] = []): Response {
  const headers = new Headers({ "Cache-Control": "no-store", "X-Request-ID": requestId });
  for (const cookie of cookies) headers.append("Set-Cookie", cookie);
  return new Response(null, { status: 204, headers });
}

function unavailable(result: Extract<ApiResult, { kind: "unavailable" }>, requestId: string) {
  return result.timedOut
    ? problemResponse(
        504,
        "upstream_timeout",
        "O serviço demorou para responder. Tente novamente.",
        requestId,
      )
    : problemResponse(
        502,
        "upstream_unavailable",
        "Serviço temporariamente indisponível. Tente novamente.",
        requestId,
      );
}

const PREAUTH_ERRORS = new Set(["preauth_invalid", "preauth_expired"]);

/** Repassa o erro da API no formato padrão, sem cabeçalhos internos. */
function forwardProblem(
  result: Extract<ApiResult, { kind: "response" }>,
  requestId: string,
  secure: boolean,
): Response {
  const body = isProblem(result.body)
    ? result.body
    : problemBody("upstream_error", "Não foi possível concluir a operação.", requestId);
  const headers = new Headers({
    "Content-Type": "application/problem+json",
    "Cache-Control": "no-store",
    "X-Request-ID": requestId,
  });
  const retryAfter = result.headers.get("retry-after");
  if (retryAfter && /^\d{1,6}$/.test(retryAfter)) headers.set("Retry-After", retryAfter);
  if (isProblem(result.body) && PREAUTH_ERRORS.has(result.body.code)) {
    headers.append(
      "Set-Cookie",
      serializeCookie(sessionCookieNames(secure).preauth, "", expiredCookieOptions(secure)),
    );
  }
  const status = result.status >= 400 && result.status < 600 ? result.status : 502;
  return new Response(JSON.stringify(body), { status, headers });
}

function sessionContext(session: unknown): string | null {
  if (typeof session !== "object" || session === null) return null;
  const value = (session as Record<string, unknown>).context;
  return typeof value === "string" ? value : null;
}

function mapOptions(raw: unknown, config: ServerConfig): ContextOption[] {
  if (!Array.isArray(raw)) return [];
  const options: ContextOption[] = [];
  for (const item of raw) {
    if (typeof item !== "object" || item === null) continue;
    const option = item as Record<string, unknown>;
    const target = option.target;
    if (typeof target !== "string") continue;
    if (option.type === "platform") {
      options.push({ target, type: "platform", tenant: null, url: null });
      continue;
    }
    const tenant = option.tenant as Record<string, unknown> | null | undefined;
    if (
      option.type !== "tenant" ||
      !tenant ||
      typeof tenant.id !== "string" ||
      typeof tenant.slug !== "string" ||
      typeof tenant.display_name !== "string" ||
      !/^[a-z][a-z0-9]{2,39}$/.test(tenant.slug)
    ) {
      continue;
    }
    options.push({
      target,
      type: "tenant",
      tenant: { id: tenant.id, slug: tenant.slug, display_name: tenant.display_name },
      url: `${config.ALVORVIA_PUBLIC_SCHEME}://${tenant.slug}.${config.ALVORVIA_BASE_DOMAIN}${config.ALVORVIA_PUBLIC_PORT ? `:${config.ALVORVIA_PUBLIC_PORT}` : ""}/login`,
    });
  }
  return options;
}

/** Converte o resultado de login/MFA/seleção da API em resposta do BFF com cookies. */
async function loginStep(result: ApiResult, env: ActionEnv): Promise<Response> {
  const { requestId } = env.api;
  const secure = env.config.SESSION_COOKIE_SECURE;
  if (result.kind === "unavailable") return unavailable(result, requestId);
  if (result.status !== 200) return forwardProblem(result, requestId, secure);

  const body = (result.body ?? {}) as Record<string, unknown>;
  const status = body.status;
  if (status === "authenticated") {
    const tokens = parseIssuedTokens(body);
    if (!tokens) {
      return problemResponse(502, "upstream_error", "Resposta inesperada do serviço.", requestId);
    }
    const context = sessionContext(body.session);
    const expected = env.hostKind === "console" ? ["platform"] : ["tenant", "support"];
    if (!context || !expected.includes(context)) {
      // Sessão emitida para outro tipo de host (ex.: login de instituição no Console):
      // revoga o refresh e orienta o usuário a entrar pelo endereço certo.
      await callApi(
        "POST",
        "auth/logout/",
        { refresh: tokens.refresh },
        { ...env.api, accessToken: tokens.access },
      );
      return problemResponse(
        403,
        "use_tenant_host",
        "Entre pelo endereço da sua instituição.",
        requestId,
      );
    }
    const payload: AuthClientResult = { status: "authenticated", session: body.session };
    if (Array.isArray(body.recovery_codes)) {
      payload.recovery_codes = body.recovery_codes.filter(
        (c): c is string => typeof c === "string",
      );
    }
    return json(payload, 200, requestId, sessionSetCookies(tokens, secure));
  }

  if (status === "mfa_required" || status === "mfa_setup_required" || status === "select_tenant") {
    const preauth = body.preauth_token;
    if (typeof preauth !== "string") {
      return problemResponse(502, "upstream_error", "Resposta inesperada do serviço.", requestId);
    }
    const payload: AuthClientResult = { status };
    if (status === "select_tenant") payload.options = mapOptions(body.options, env.config);
    return json(payload, 200, requestId, [preauthSetCookie(preauth, secure)]);
  }
  return problemResponse(502, "upstream_error", "Resposta inesperada do serviço.", requestId);
}

function missingPreauth(requestId: string): Response {
  return problemResponse(
    401,
    "preauth_expired",
    "Sua verificação expirou. Entre novamente.",
    requestId,
  );
}

function toDataUri(svg: string): string {
  return `data:image/svg+xml;base64,${Buffer.from(svg, "utf-8").toString("base64")}`;
}

async function runAction(action: AuthAction, input: unknown, env: ActionEnv): Promise<Response> {
  const { api, config } = env;
  const { requestId } = api;
  const secure = config.SESSION_COOKIE_SECURE;
  const invalid = () =>
    problemResponse(422, "validation_error", "Verifique os dados informados.", requestId);

  switch (action) {
    case "login": {
      const data = loginSchema.safeParse(input);
      if (!data.success) return invalid();
      return loginStep(await callApi("POST", "auth/login/", data.data, api), env);
    }
    case "mfa-verify": {
      const data = codeSchema.safeParse(input);
      if (!data.success) return invalid();
      if (!env.preauth) return missingPreauth(requestId);
      const body = { preauth_token: env.preauth, code: data.data.code };
      return loginStep(await callApi("POST", "auth/mfa/verify/", body, api), env);
    }
    case "select": {
      const data = selectSchema.safeParse(input);
      if (!data.success) return invalid();
      if (!env.preauth) return missingPreauth(requestId);
      if (env.hostKind === "console" && data.data.target !== "platform") {
        return problemResponse(
          403,
          "use_tenant_host",
          "Entre pelo endereço da sua instituição.",
          requestId,
        );
      }
      const body = { preauth_token: env.preauth, target: data.data.target };
      return loginStep(await callApi("POST", "auth/select-tenant/", body, api), env);
    }
    case "mfa-setup": {
      const body = env.preauth ? { preauth_token: env.preauth } : {};
      const context = env.preauth ? api : { ...api, accessToken: env.access };
      if (!env.preauth && !env.access) return missingPreauth(requestId);
      const result = await callApi("POST", "auth/mfa/setup/", body, context);
      if (result.kind === "unavailable") return unavailable(result, requestId);
      if (result.status !== 200) return forwardProblem(result, requestId, secure);
      const setup = (result.body ?? {}) as Record<string, unknown>;
      if (typeof setup.qr_svg !== "string" || typeof setup.secret !== "string") {
        return problemResponse(502, "upstream_error", "Resposta inesperada do serviço.", requestId);
      }
      return json({ secret: setup.secret, qr: toDataUri(setup.qr_svg) }, 200, requestId);
    }
    case "mfa-confirm": {
      const data = totpSchema.safeParse(input);
      if (!data.success) return invalid();
      if (env.preauth) {
        const body = { preauth_token: env.preauth, code: data.data.code };
        return loginStep(await callApi("POST", "auth/mfa/confirm/", body, api), env);
      }
      if (!env.access) return missingPreauth(requestId);
      const result = await callApi("POST", "auth/mfa/confirm/", data.data, {
        ...api,
        accessToken: env.access,
      });
      if (result.kind === "unavailable") return unavailable(result, requestId);
      if (result.status !== 200) return forwardProblem(result, requestId, secure);
      const body = (result.body ?? {}) as Record<string, unknown>;
      const codes = Array.isArray(body.recovery_codes)
        ? body.recovery_codes.filter((c): c is string => typeof c === "string")
        : [];
      return json({ status: "mfa_enabled", recovery_codes: codes }, 200, requestId);
    }
    case "password-forgot":
    case "password-reset":
    case "invitation-accept": {
      const schema =
        action === "password-forgot"
          ? forgotSchema
          : action === "password-reset"
            ? resetSchema
            : invitationSchema;
      const data = schema.safeParse(input);
      if (!data.success) return invalid();
      const path =
        action === "password-forgot"
          ? "auth/password/forgot/"
          : action === "password-reset"
            ? "auth/password/reset/"
            : "auth/invitations/accept/";
      const result = await callApi("POST", path, data.data, api);
      if (result.kind === "unavailable") return unavailable(result, requestId);
      if (result.status >= 400) return forwardProblem(result, requestId, secure);
      // Redefinir a senha encerra todas as sessões (RN-IAM-004): limpa os cookies locais também.
      const cookies = action === "password-reset" ? clearSessionCookies(secure) : [];
      return json(
        { status: action === "password-forgot" ? "accepted" : "done" },
        200,
        requestId,
        cookies,
      );
    }
    case "logout": {
      if (env.access && env.refresh) {
        await callApi(
          "POST",
          "auth/logout/",
          { refresh: env.refresh },
          { ...api, accessToken: env.access },
        );
      }
      return noContent(requestId, clearSessionCookies(secure));
    }
    case "logout-all": {
      if (!env.access) return noContent(requestId, clearSessionCookies(secure));
      const result = await callApi("POST", "auth/logout-all/", undefined, {
        ...api,
        accessToken: env.access,
      });
      if (result.kind === "unavailable") return unavailable(result, requestId);
      if (result.status >= 400 && result.status !== 401) {
        return forwardProblem(result, requestId, secure);
      }
      return noContent(requestId, clearSessionCookies(secure));
    }
  }
}

async function readJsonBody(
  request: Request,
): Promise<{ ok: true; value: unknown } | { ok: false }> {
  const declared = Number(request.headers.get("content-length") ?? "0");
  if (declared > MAX_AUTH_BODY_BYTES) return { ok: false };
  const text = await request.text();
  if (text.length > MAX_AUTH_BODY_BYTES) return { ok: false };
  if (!text) return { ok: true, value: {} };
  try {
    return { ok: true, value: JSON.parse(text) as unknown };
  } catch {
    return { ok: false };
  }
}

export async function handleAuthAction(
  action: string,
  request: Request,
  config: ServerConfig,
  fetchImpl?: typeof fetch,
): Promise<Response> {
  const guard = guardBffRequest(request, config);
  if (!guard.ok) return guard.response;
  const { requestId } = guard;
  if (!isAuthAction(action)) {
    return problemResponse(404, "not_found", "Recurso não encontrado.", requestId);
  }
  if (request.method.toUpperCase() !== "POST") {
    return problemResponse(405, "method_not_allowed", "Método não permitido.", requestId);
  }
  const body = await readJsonBody(request);
  if (!body.ok) {
    return problemResponse(400, "invalid_body", "Conteúdo da requisição inválido.", requestId);
  }

  const names = sessionCookieNames(config.SESSION_COOKIE_SECURE);
  const api: ApiCallContext = {
    config,
    tenantSlug: guard.tenantSlug,
    requestId,
    clientIp: clientIpFrom(request.headers, config.TRUSTED_PROXY_COUNT),
    userAgent: request.headers.get("user-agent"),
    ...(fetchImpl ? { fetchImpl } : {}),
  };
  const preauth = readCookie(request.headers, names.preauth);
  // Ações da conta autenticada usam o access token: renova antes, se preciso.
  const needsSession = SESSION_ACTIONS.has(action) && !(preauth && PREAUTH_ACTIONS.has(action));
  const fresh = needsSession
    ? await ensureFreshSession(request.headers, api)
    : {
        access: readCookie(request.headers, names.access),
        refresh: readCookie(request.headers, names.refresh),
        cookies: [],
      };
  const env: ActionEnv = {
    config,
    hostKind: guard.tenantSlug ? "tenant" : "console",
    preauth,
    access: fresh.access,
    refresh: fresh.refresh,
    api,
  };
  return withLeadingCookies(await runAction(action, body.value, env), fresh.cookies);
}
