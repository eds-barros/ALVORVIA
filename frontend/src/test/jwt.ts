/** JWT de teste (assinatura falsa): o BFF só lê o `exp`. */
function b64url(value: string): string {
  return btoa(value).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

export function fakeJwt(expSecondsFromNow: number, extra: Record<string, unknown> = {}): string {
  const header = b64url(JSON.stringify({ alg: "HS256", typ: "JWT" }));
  const payload = b64url(
    JSON.stringify({ exp: Math.floor(Date.now() / 1000) + expSecondsFromNow, ...extra }),
  );
  return `${header}.${payload}.assinatura`;
}

/** Resposta JSON para `fetch` simulado. */
export function jsonResponse(body: unknown, status = 200, headers: Record<string, string> = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...headers },
  });
}
