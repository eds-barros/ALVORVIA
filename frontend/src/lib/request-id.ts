/** Mesma regra do backend (`apps.core.middleware._SAFE_ID`). */
const SAFE_REQUEST_ID = /^[A-Za-z0-9._-]{1,64}$/;

export function isSafeRequestId(value: string | null | undefined): value is string {
  return typeof value === "string" && SAFE_REQUEST_ID.test(value);
}

/** Reaproveita o X-Request-ID recebido se for seguro; senão gera um novo. */
export function ensureRequestId(incoming: string | null | undefined): string {
  return isSafeRequestId(incoming) ? incoming : crypto.randomUUID().replaceAll("-", "");
}
