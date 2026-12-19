/**
 * IP do cliente visto pelo Next.js, considerando só os proxies confiáveis (ALB).
 *
 * Cada proxy confiável acrescenta um endereço ao **fim** do `X-Forwarded-For`; os primeiros
 * itens vêm do cliente e podem ser forjados. Mesma regra do backend (`TRUSTED_PROXY_COUNT`).
 */
const IP_PATTERN = /^[0-9a-fA-F:.]{2,45}$/;

export function clientIpFrom(headers: Headers, trustedProxies: number): string | null {
  if (trustedProxies <= 0) return null;
  const forwarded = headers.get("x-forwarded-for");
  if (!forwarded) return null;
  const addresses = forwarded
    .split(",")
    .map((item) => item.trim())
    .filter(Boolean);
  if (addresses.length === 0) return null;
  const candidate = addresses[addresses.length - Math.min(trustedProxies, addresses.length)];
  return candidate && IP_PATTERN.test(candidate) ? candidate : null;
}
