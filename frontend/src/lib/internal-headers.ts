/** Cabeçalhos que o `proxy.ts` injeta para as páginas; os vindos do cliente são descartados. */
export const INTERNAL_HEADERS = {
  nonce: "x-nonce",
  requestId: "x-request-id",
  tenant: "x-alvorvia-tenant",
  area: "x-alvorvia-host-kind",
} as const;
