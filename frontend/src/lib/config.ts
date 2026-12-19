import { z } from "zod";

/**
 * Configuração do servidor Next.js (BFF), lida de variáveis de ambiente.
 *
 * Nada aqui é exposto ao navegador: nenhuma variável usa o prefixo `NEXT_PUBLIC_`.
 */
const booleanFromEnv = z
  .enum(["true", "false", "1", "0"])
  .transform((value) => value === "true" || value === "1");

const ServerConfigSchema = z.object({
  API_INTERNAL_URL: z.url({ protocol: /^https?$/ }),
  ALVORVIA_BASE_DOMAIN: z
    .string()
    .min(3)
    .regex(/^[a-z0-9.-]+$/, "Domínio base inválido"),
  ALVORVIA_CONSOLE_HOST: z
    .string()
    .min(3)
    .regex(/^[a-z0-9.-]+$/, "Host do console inválido"),
  SESSION_COOKIE_SECURE: booleanFromEnv.default(true),
  API_TIMEOUT_MS: z.coerce.number().int().min(1000).max(120000).default(15000),
  /** Esquema dos links entre hosts (ex.: do Console para o login de uma instituição). */
  ALVORVIA_PUBLIC_SCHEME: z.enum(["https", "http"]).default("https"),
  /** Porta pública dos links entre hosts; vazia em staging/produção (443), `3010` no local. */
  ALVORVIA_PUBLIC_PORT: z
    .string()
    .regex(/^(\d{1,5})?$/, "Porta inválida")
    .default(""),
  /**
   * Proxies confiáveis à frente do Next.js que acrescentam IP ao `X-Forwarded-For` (ALB = 1).
   * O BFF repassa à API somente o IP do cliente calculado com esse número.
   */
  TRUSTED_PROXY_COUNT: z.coerce.number().int().min(0).max(5).default(0),
});

export type ServerConfig = z.infer<typeof ServerConfigSchema>;

export class ConfigurationError extends Error {
  override name = "ConfigurationError";
}

/** Valida o ambiente; falha cedo e sem expor valores sensíveis na mensagem. */
export function parseServerConfig(env: Record<string, string | undefined>): ServerConfig {
  const result = ServerConfigSchema.safeParse(env);
  if (!result.success) {
    const fields = result.error.issues.map((issue) => issue.path.join(".")).join(", ");
    throw new ConfigurationError(`Configuração do servidor inválida: ${fields}`);
  }
  return result.data;
}

let cached: ServerConfig | undefined;

export function getServerConfig(): ServerConfig {
  cached ??= parseServerConfig(process.env);
  return cached;
}

/** Somente para testes. */
export function resetServerConfigCache(): void {
  cached = undefined;
}
